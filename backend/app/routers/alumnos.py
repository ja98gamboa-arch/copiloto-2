import json
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import importacion
from ..audit import registrar
from ..db import get_db
from ..deps import get_current_user
from ..models import Alumno, Group, User
from .grupos import _obtener_propio

router = APIRouter(tags=["alumnos"])


class AlumnoIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=80)
    apellidos: str = Field(min_length=1, max_length=80)
    matricula: str = Field(default="", max_length=30, pattern=r"^[A-Za-z0-9_-]*$")
    activo: bool = True


def _a_dict(alumno: Alumno) -> dict:
    return {
        "id": alumno.id,
        "nombre": alumno.nombre,
        "apellidos": alumno.apellidos,
        "matricula": alumno.matricula,
        "activo": alumno.activo,
    }


def _sincronizar_numero(db: Session, grupo: Group) -> None:
    """El número de alumnos del grupo siempre sale de la lista real de activos."""
    grupo.numero_alumnos = (
        db.query(Alumno).filter(Alumno.group_id == grupo.id, Alumno.activo.is_(True)).count()
    )


def _alumno_propio(db: Session, usuario: User, alumno_id: int) -> Alumno:
    alumno = db.get(Alumno, alumno_id)
    if alumno is None:
        raise HTTPException(status_code=404, detail="Alumno no encontrado")
    _obtener_propio(db, usuario, alumno.group_id)  # lanza 404 si el grupo no es del docente
    return alumno


@router.get("/grupos/{grupo_id}/alumnos")
def listar(grupo_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    grupo = _obtener_propio(db, usuario, grupo_id)
    alumnos = sorted(grupo.alumnos, key=lambda a: (a.apellidos.lower(), a.nombre.lower()))
    return [_a_dict(a) for a in alumnos]


@router.post("/grupos/{grupo_id}/alumnos", status_code=201)
def crear(
    grupo_id: int,
    body: AlumnoIn,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    grupo = _obtener_propio(db, usuario, grupo_id)
    alumno = Alumno(group_id=grupo.id, **body.model_dump())
    db.add(alumno)
    db.flush()
    _sincronizar_numero(db, grupo)
    db.commit()
    db.refresh(alumno)
    registrar(db, usuario.id, "alumno.crear", f"grupo={grupo.id}")
    return _a_dict(alumno)


@router.put("/alumnos/{alumno_id}")
def actualizar(
    alumno_id: int,
    body: AlumnoIn,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    alumno = _alumno_propio(db, usuario, alumno_id)
    for campo, valor in body.model_dump().items():
        setattr(alumno, campo, valor)
    db.flush()
    _sincronizar_numero(db, alumno.grupo)
    db.commit()
    db.refresh(alumno)
    registrar(db, usuario.id, "alumno.actualizar", f"id={alumno.id}")
    return _a_dict(alumno)


@router.delete("/alumnos/{alumno_id}", status_code=204)
def eliminar(alumno_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    alumno = _alumno_propio(db, usuario, alumno_id)
    if alumno.calificaciones:
        raise HTTPException(
            status_code=409,
            detail="Este alumno tiene calificaciones registradas. Dé de baja al alumno para conservar su historial.",
        )
    grupo = alumno.grupo
    db.delete(alumno)
    db.flush()
    _sincronizar_numero(db, grupo)
    db.commit()
    registrar(db, usuario.id, "alumno.eliminar", f"id={alumno_id}")
    return Response(status_code=204)


@router.get("/alumnos/plantilla/{formato}")
def descargar_plantilla(formato: Literal["xlsx", "csv"], usuario: User = Depends(get_current_user)):
    contenido, nombre, tipo = importacion.plantilla(formato)
    return Response(
        content=contenido,
        media_type=tipo,
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


def _resumen(analizadas: list[importacion.FilaAnalizada]) -> dict:
    validas = [f for f in analizadas if f.valida]
    return {
        "filas": len(analizadas),
        "nuevas": len([f for f in validas if f.duplicado is None]),
        "con_errores": len([f for f in analizadas if not f.valida]),
        "duplicadas_grupo": len([f for f in validas if f.duplicado == "grupo"]),
        "duplicadas_archivo": len([f for f in validas if f.duplicado == "archivo"]),
    }


def _fila_a_dict(fila: importacion.FilaAnalizada) -> dict:
    return {
        "fila": fila.numero,
        "datos": fila.datos,
        "errores": fila.errores,
        "duplicado": fila.duplicado,
        "valida": fila.valida,
    }


@router.post("/grupos/{grupo_id}/alumnos/importar")
def importar(
    grupo_id: int,
    archivo: UploadFile = File(...),
    modo: Literal["previa", "confirmar"] = Form("previa"),
    mapeo: str = Form(""),
    duplicados: Literal["omitir", "actualizar"] = Form("omitir"),
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    grupo = _obtener_propio(db, usuario, grupo_id)
    try:
        encabezados, filas = importacion.leer_archivo(archivo.filename or "", archivo.file.read())
    except importacion.ErrorImportacion as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    if mapeo:
        try:
            columnas_elegidas = json.loads(mapeo)
        except json.JSONDecodeError:
            raise HTTPException(status_code=422, detail="El mapeo de columnas no es válido.")
    else:
        columnas_elegidas = importacion.sugerir_mapeo(encabezados)

    # En la vista previa sin mapeo completo, solo se devuelven las columnas para que el docente elija.
    try:
        importacion.validar_mapeo(columnas_elegidas, encabezados)
    except importacion.ErrorImportacion as exc:
        if modo == "previa" and not mapeo:
            return {"columnas": encabezados, "sugerido": columnas_elegidas, "filas": [], "resumen": None}
        raise HTTPException(status_code=422, detail=str(exc))

    existentes = [
        {"id": a.id, "nombre": a.nombre, "apellidos": a.apellidos, "matricula": a.matricula}
        for a in grupo.alumnos
    ]
    analizadas = importacion.analizar(filas, columnas_elegidas, existentes)

    if modo == "previa":
        return {
            "columnas": encabezados,
            "sugerido": columnas_elegidas,
            "filas": [_fila_a_dict(f) for f in analizadas],
            "resumen": _resumen(analizadas),
        }

    # Confirmación: el servidor vuelve a validar todo. Lo que envió la pantalla no se usa directamente.
    creados = actualizados = omitidos = 0
    for fila in analizadas:
        if not fila.valida:
            continue  # las filas con errores se cuentan aparte en con_errores
        if fila.duplicado == "archivo":
            omitidos += 1
            continue
        if fila.duplicado == "grupo":
            if duplicados == "actualizar" and fila.alumno_existente_id is not None:
                alumno = db.get(Alumno, fila.alumno_existente_id)
                alumno.nombre = fila.datos["nombre"]
                alumno.apellidos = fila.datos["apellidos"]
                alumno.matricula = fila.datos["matricula"]
                alumno.activo = True
                actualizados += 1
            else:
                omitidos += 1
            continue
        db.add(
            Alumno(
                group_id=grupo.id,
                nombre=fila.datos["nombre"],
                apellidos=fila.datos["apellidos"],
                matricula=fila.datos["matricula"],
                activo=True,
            )
        )
        creados += 1

    db.flush()
    _sincronizar_numero(db, grupo)
    db.commit()
    registrar(
        db,
        usuario.id,
        "alumnos.importar",
        f"grupo={grupo.id} creados={creados} actualizados={actualizados} omitidos={omitidos}",
    )
    return {
        "creados": creados,
        "actualizados": actualizados,
        "omitidos": omitidos,
        "con_errores": len([f for f in analizadas if not f.valida]),
    }
