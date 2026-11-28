from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..acceso import membresia_de
from ..audit import registrar
from ..cuentas import NOMBRE_PERSONAL_PARA_MOSTRAR, ahora, asegurar_espacio_personal, como_utc, generar_codigo_invitacion
from ..db import get_db
from ..deps import es_administrador, get_current_user, require_admin
from ..limite import intentos_invitacion
from ..models import Group, Institucion, Invitacion, Membresia, User

router = APIRouter(prefix="/instituciones", tags=["instituciones"])


class InstitucionIn(BaseModel):
    nombre: str = Field(min_length=3, max_length=120)


class InstitucionActualizar(BaseModel):
    nombre: str = Field(min_length=3, max_length=120)
    activa: bool = True


class MiembroIn(BaseModel):
    user_id: int = Field(gt=0)
    rol: str = Field(default="docente", pattern=r"^(director|docente)$")


class CodigoIn(BaseModel):
    codigo: str = Field(min_length=4, max_length=16)


class InvitacionIn(BaseModel):
    rol: Literal["docente", "director"] = "docente"
    dias: int = Field(default=7, ge=1, le=30)
    usos_max: int = Field(default=25, ge=1, le=500)


def _a_dict(institucion: Institucion) -> dict:
    personal = institucion.tipo == "personal"
    return {
        "id": institucion.id,
        "nombre": NOMBRE_PERSONAL_PARA_MOSTRAR if personal else institucion.nombre,
        "activa": institucion.activa,
    }


def _obtener_institucional(db: Session, institucion_id: int) -> Institucion:
    """Los espacios personales no se administran como instituciones."""
    institucion = db.get(Institucion, institucion_id)
    if institucion is None or institucion.tipo != "institucional":
        raise HTTPException(status_code=404, detail="Institución no encontrada")
    return institucion


def _exigir_director(db: Session, usuario: User, institucion_id: int) -> None:
    membresia = membresia_de(db, usuario, institucion_id)
    if membresia is None or membresia.rol != "director":
        raise HTTPException(status_code=403, detail="Solo un director de la institución puede hacer esto")


def _membresias_de(db: Session, usuario: User, solo_institucionales: bool) -> list[dict]:
    consulta = db.query(Membresia).join(Institucion).filter(Membresia.user_id == usuario.id)
    if solo_institucionales:
        consulta = consulta.filter(Institucion.tipo == "institucional")
    membresias = consulta.order_by(Membresia.institucion_id).all()
    return [{**_a_dict(m.institucion), "rol": m.rol} for m in membresias]


@router.get("/mias")
def mis_instituciones(usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Instituciones a las que pertenece el usuario, con su rol en cada una."""
    return _membresias_de(db, usuario, solo_institucionales=True)


@router.get("/espacios")
def mis_espacios(usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Dónde puede trabajar: su espacio individual y sus instituciones. Se usa para elegir dónde crear grupos."""
    asegurar_espacio_personal(db, usuario)
    filas = db.query(Membresia).join(Institucion).filter(Membresia.user_id == usuario.id).all()
    espacios = [
        {**_a_dict(m.institucion), "rol": m.rol, "tipo": m.institucion.tipo}
        for m in filas
    ]
    return sorted(espacios, key=lambda e: e["tipo"] != "personal")


@router.get("")
def listar(_admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    instituciones = (
        db.query(Institucion)
        .filter(Institucion.tipo == "institucional")
        .order_by(Institucion.nombre)
        .all()
    )
    return [_a_dict(i) for i in instituciones]


@router.post("", status_code=201)
def crear(body: InstitucionIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    institucion = Institucion(nombre=body.nombre.strip(), tipo="institucional")
    db.add(institucion)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Ya existe una institución con ese nombre")
    db.refresh(institucion)
    registrar(db, admin.id, "institucion.crear", f"id={institucion.id}")
    return _a_dict(institucion)


@router.post("/nueva", status_code=201)
def crear_propia(body: InstitucionIn, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Cualquier usuario puede registrar una institución. Quien la crea queda como director."""
    institucion = Institucion(nombre=body.nombre.strip(), tipo="institucional", propietario_id=usuario.id)
    db.add(institucion)
    try:
        db.flush()
        db.add(Membresia(user_id=usuario.id, institucion_id=institucion.id, rol="director"))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Ya existe una institución con ese nombre")
    db.refresh(institucion)
    registrar(db, usuario.id, "institucion.crear_propia", f"id={institucion.id}")
    return {**_a_dict(institucion), "rol": "director"}


@router.post("/unirse")
def unirse(
    body: CodigoIn,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Une al usuario a una institución con un código de invitación vigente."""
    clave = f"usuario:{usuario.id}"
    if intentos_invitacion.bloqueado(clave, 10, 15 * 60):
        raise HTTPException(status_code=429, detail="Demasiados intentos. Espere unos minutos.")

    codigo = body.codigo.strip().upper()
    invitacion = db.query(Invitacion).filter(Invitacion.codigo == codigo).first()
    vigente = (
        invitacion is not None
        and invitacion.activa
        and como_utc(invitacion.expira_en) > ahora()
        and invitacion.usos < invitacion.usos_max
    )
    if not vigente:
        intentos_invitacion.registrar_fallo(clave, 15 * 60)
        raise HTTPException(status_code=404, detail="El código no es válido, venció o ya no tiene lugares disponibles.")

    institucion = db.get(Institucion, invitacion.institucion_id)
    if institucion is None or not institucion.activa:
        raise HTTPException(status_code=403, detail="La institución está desactivada")
    if membresia_de(db, usuario, institucion.id) is not None:
        raise HTTPException(status_code=409, detail="Ya pertenece a esta institución")

    db.add(Membresia(user_id=usuario.id, institucion_id=institucion.id, rol=invitacion.rol))
    invitacion.usos += 1
    db.commit()
    registrar(db, usuario.id, "institucion.unirse", f"id={institucion.id}")
    return {**_a_dict(institucion), "rol": invitacion.rol}


@router.put("/{institucion_id}")
def actualizar(
    institucion_id: int,
    body: InstitucionActualizar,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    institucion = _obtener_institucional(db, institucion_id)
    institucion.nombre = body.nombre.strip()
    institucion.activa = body.activa
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Ya existe una institución con ese nombre")
    db.refresh(institucion)
    registrar(db, admin.id, "institucion.actualizar", f"id={institucion.id}")
    return _a_dict(institucion)


@router.get("/{institucion_id}/miembros")
def miembros(institucion_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Lista de integrantes: la ven el administrador y los directores de esa institución."""
    institucion = _obtener_institucional(db, institucion_id)
    if not es_administrador(usuario):
        _exigir_director(db, usuario, institucion.id)
    filas = db.query(Membresia).filter(Membresia.institucion_id == institucion_id).order_by(Membresia.id).all()
    return [{"user_id": m.user_id, "username": m.usuario.username, "rol": m.rol} for m in filas]


@router.post("/{institucion_id}/miembros", status_code=201)
def asignar_miembro(
    institucion_id: int,
    body: MiembroIn,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    institucion = _obtener_institucional(db, institucion_id)
    usuario = db.get(User, body.user_id)
    if usuario is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    existente = membresia_de(db, usuario, institucion.id)
    if existente:
        existente.rol = body.rol
    else:
        db.add(Membresia(user_id=usuario.id, institucion_id=institucion.id, rol=body.rol))
    db.commit()
    registrar(db, admin.id, "institucion.miembro", f"user={usuario.id}:{body.rol}:inst={institucion.id}")
    return {"user_id": usuario.id, "username": usuario.username, "rol": body.rol}


@router.delete("/{institucion_id}/miembros/{user_id}", status_code=204)
def quitar_miembro(
    institucion_id: int,
    user_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    membresia = (
        db.query(Membresia)
        .filter(Membresia.user_id == user_id, Membresia.institucion_id == institucion_id)
        .first()
    )
    if membresia is None:
        raise HTTPException(status_code=404, detail="Esa persona no pertenece a la institución")
    grupos = db.query(Group).filter(Group.owner_id == user_id, Group.institucion_id == institucion_id).count()
    if grupos:
        raise HTTPException(
            status_code=409,
            detail=f"No se puede quitar: la persona tiene {grupos} grupo(s) en esta institución.",
        )
    db.delete(membresia)
    db.commit()
    registrar(db, admin.id, "institucion.quitar_miembro", f"user={user_id}:inst={institucion_id}")
    return Response(status_code=204)


@router.get("/{institucion_id}/invitaciones")
def listar_invitaciones(institucion_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    institucion = _obtener_institucional(db, institucion_id)
    _exigir_director(db, usuario, institucion.id)
    filas = (
        db.query(Invitacion)
        .filter(Invitacion.institucion_id == institucion.id)
        .order_by(Invitacion.id.desc())
        .all()
    )
    return [
        {
            "id": i.id,
            "codigo": i.codigo,
            "rol": i.rol,
            "expira_en": como_utc(i.expira_en).isoformat(),
            "usos": i.usos,
            "usos_max": i.usos_max,
            "vigente": i.activa and como_utc(i.expira_en) > ahora() and i.usos < i.usos_max,
        }
        for i in filas
    ]


@router.post("/{institucion_id}/invitaciones", status_code=201)
def crear_invitacion(
    institucion_id: int,
    body: InvitacionIn,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    institucion = _obtener_institucional(db, institucion_id)
    _exigir_director(db, usuario, institucion.id)
    invitacion = Invitacion(
        institucion_id=institucion.id,
        codigo=generar_codigo_invitacion(),
        rol=body.rol,
        creado_por=usuario.id,
        expira_en=ahora() + timedelta(days=body.dias),
        usos_max=body.usos_max,
        usos=0,
        activa=True,
    )
    db.add(invitacion)
    db.commit()
    db.refresh(invitacion)
    registrar(db, usuario.id, "institucion.invitacion", f"id={invitacion.id}:inst={institucion.id}")
    return {
        "id": invitacion.id,
        "codigo": invitacion.codigo,
        "rol": invitacion.rol,
        "expira_en": como_utc(invitacion.expira_en).isoformat(),
        "usos": 0,
        "usos_max": invitacion.usos_max,
        "vigente": True,
    }


@router.delete("/{institucion_id}/invitaciones/{invitacion_id}", status_code=204)
def revocar_invitacion(
    institucion_id: int,
    invitacion_id: int,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    institucion = _obtener_institucional(db, institucion_id)
    _exigir_director(db, usuario, institucion.id)
    invitacion = db.get(Invitacion, invitacion_id)
    if invitacion is None or invitacion.institucion_id != institucion.id:
        raise HTTPException(status_code=404, detail="Invitación no encontrada")
    invitacion.activa = False
    db.commit()
    registrar(db, usuario.id, "institucion.invitacion_revocada", f"id={invitacion.id}")
    return Response(status_code=204)
