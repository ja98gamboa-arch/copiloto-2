from typing import Literal
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..acceso import exigir_membresia
from ..ai.alcance import MENSAJE_FUERA_DE_ALCANCE, SISTEMA_ALCANCE, interpretar_alcance
from ..ai.planeacion_ia import (
    SISTEMA_PLANEACION,
    acciones_publicas,
    buscar_accion,
    construir_mensaje,
    interpretar,
)
from ..ai.provider import (
    BASE_URL_OPENAI_POR_DEFECTO,
    MENSAJE_NO_DISPONIBLE,
    MODELO_ANTHROPIC_POR_DEFECTO,
    MOTIVOS,
    NOMBRES_PROVEEDOR,
    IAError,
    SinProveedor,
    configuracion_activa,
    detectar_proveedor,
    elegir_modelo,
    explicar,
    ia_configurada,
    listar_modelos,
    obtener_proveedor,
    probar_conexion,
    validar_base_url,
)
from ..audit import registrar
from ..cifrado import cifrar, descifrar
from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user, require_desarrollador
from ..models import ChatMessage, ConfiguracionIA as ConfiguracionGuardada, Planeacion, User
from .grupos import _obtener_propio as grupo_propio

router = APIRouter(prefix="/ia", tags=["ia"])

# Las demás cuentas solo ven que el servicio no está disponible; nunca el proveedor, modelo ni llave.
MENSAJE_SIN_IA = MENSAJE_NO_DISPONIBLE


class MensajeIn(BaseModel):
    mensaje: str = Field(min_length=1, max_length=4000)


# ---------- Disponibilidad para cualquier cuenta ----------

@router.get("/estado")
def estado(_usuario: User = Depends(get_current_user)):
    """Solo indica si el servicio está disponible. No revela proveedor, modelo ni llave."""
    return {"configurada": ia_configurada()}


# ---------- Configuración del servidor (solo desarrollador) ----------

def _enmascarar(llave: str) -> str:
    """Nunca se devuelve la llave completa: solo el inicio y los últimos caracteres."""
    if len(llave) <= 12:
        return "••••"
    return f"{llave[:7]}…{llave[-4:]}"


def _llave_guardada(db: Session) -> str | None:
    fila = db.get(ConfiguracionGuardada, 1)
    if fila is None or not fila.llave:
        return None
    try:
        return descifrar(fila.llave)
    except ValueError:
        return None


def _vista(db: Session) -> dict:
    fila = db.get(ConfiguracionGuardada, 1)
    llave = _llave_guardada(db)
    proveedor = fila.proveedor if fila else ""
    return {
        "guardada": bool(fila and fila.proveedor and fila.modelo),
        "activo": bool(fila and fila.activo),
        "activa": configuracion_activa() is not None,
        "proveedor": proveedor,
        "nombre_proveedor": NOMBRES_PROVEEDOR.get(proveedor, ""),
        "modelo": fila.modelo if fila else "",
        "base_url": (fila.base_url or "") if fila else "",
        "llave_guardada": _enmascarar(llave) if llave else None,
    }


@router.get("/configuracion")
def ver_configuracion(_dev: User = Depends(require_desarrollador), db: Session = Depends(get_db)):
    return _vista(db)


class ConfiguracionIAIn(BaseModel):
    proveedor: Literal["anthropic", "gemini", "openai"]
    modelo: str = Field(default="", max_length=120)
    llave: str = Field(default="", max_length=200)
    base_url: str = Field(default="", max_length=300)


def _validar_configuracion(body: ConfiguracionIAIn) -> dict:
    """Devuelve los valores listos para guardar, o lanza 422 con un mensaje claro."""
    llave = body.llave.strip()
    modelo = body.modelo.strip()
    if body.proveedor == "anthropic":
        if len(llave) < 20:
            raise HTTPException(status_code=422, detail="Escriba la API Key de Anthropic Claude.")
        return {"llave": llave, "modelo": modelo or MODELO_ANTHROPIC_POR_DEFECTO, "base_url": None}
    if body.proveedor == "gemini":
        if len(llave) < 20:
            raise HTTPException(status_code=422, detail="Escriba la llave de Google Gemini.")
        if not modelo:
            raise HTTPException(status_code=422, detail="Escriba el nombre del modelo, por ejemplo el que indique Google.")
        return {"llave": llave, "modelo": modelo, "base_url": None}
    # openai: cualquier servicio compatible
    if not modelo:
        raise HTTPException(status_code=422, detail="Escriba el nombre del modelo que quiere usar.")
    url = body.base_url.strip() or BASE_URL_OPENAI_POR_DEFECTO
    try:
        url = validar_base_url(url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if not llave and urlparse(url).hostname == "api.openai.com":
        raise HTTPException(status_code=422, detail="Escriba la llave de su servicio.")
    return {"llave": llave or None, "modelo": modelo, "base_url": url}


@router.put("/configuracion")
def guardar_configuracion(
    body: ConfiguracionIAIn,
    desarrollador: User = Depends(require_desarrollador),
    db: Session = Depends(get_db),
):
    """Guarda la configuración única del servidor. Guardar una configuración completa la activa."""
    fila = db.get(ConfiguracionGuardada, 1)
    if not body.llave.strip() and fila is not None and fila.proveedor == body.proveedor:
        # Si el campo de la llave va vacío al cambiar el modelo, se conserva la que ya estaba guardada.
        body = body.model_copy(update={"llave": _llave_guardada(db) or ""})
    valores = _validar_configuracion(body)
    if fila is None:
        fila = ConfiguracionGuardada(id=1)
        db.add(fila)
    fila.proveedor = body.proveedor
    fila.modelo = valores["modelo"]
    fila.base_url = valores["base_url"]
    fila.llave = cifrar(valores["llave"]) if valores["llave"] else None
    fila.activo = True
    fila.actualizado_por = desarrollador.id
    db.commit()
    registrar(db, desarrollador.id, "ia.configuracion_guardada", body.proveedor)
    return _vista(db)


class ActivoIn(BaseModel):
    activo: bool


@router.post("/activo")
def cambiar_activo(body: ActivoIn, desarrollador: User = Depends(require_desarrollador), db: Session = Depends(get_db)):
    """Activa o desactiva el servicio de IA para todas las cuentas, sin borrar la configuración."""
    fila = db.get(ConfiguracionGuardada, 1)
    if body.activo and (fila is None or not fila.proveedor):
        raise HTTPException(status_code=422, detail="Primero guarde la configuración de IA.")
    if fila is None:
        raise HTTPException(status_code=422, detail="Primero guarde la configuración de IA.")
    fila.activo = body.activo
    fila.actualizado_por = desarrollador.id
    db.commit()
    if body.activo and configuracion_activa() is None:
        fila.activo = False
        db.commit()
        raise HTTPException(status_code=422, detail="La configuración está incompleta. Agregue la API Key y vuelva a guardar.")
    registrar(db, desarrollador.id, "ia.activacion_cambiada", "activo" if body.activo else "inactivo")
    return _vista(db)


@router.delete("/llave", status_code=204)
def borrar_llave(desarrollador: User = Depends(require_desarrollador), db: Session = Depends(get_db)):
    """Borra la API Key guardada y desactiva el servicio. El proveedor y el modelo se conservan."""
    fila = db.get(ConfiguracionGuardada, 1)
    if fila is not None:
        fila.llave = None
        fila.activo = False
        fila.actualizado_por = desarrollador.id
        db.commit()
    registrar(db, desarrollador.id, "ia.llave_borrada", "")
    return Response(status_code=204)


class ModelosIn(BaseModel):
    proveedor: Literal["anthropic", "gemini", "openai"]
    llave: str = Field(default="", max_length=200)
    base_url: str = Field(default="", max_length=300)


class DeteccionIn(BaseModel):
    llave: str = Field(default="", max_length=200)
    base_url: str = Field(default="", max_length=300)


def _llave_para(db: Session, llave: str, proveedor: str | None) -> str:
    """La llave escrita; si el campo va vacío, la guardada, siempre que sea del mismo proveedor."""
    escrita = llave.strip()
    if escrita:
        return escrita
    fila = db.get(ConfiguracionGuardada, 1)
    if fila is not None and fila.proveedor and (proveedor is None or fila.proveedor == proveedor):
        return _llave_guardada(db) or ""
    return ""


def _fallo(exc: IAError) -> dict:
    return {"ok": False, "motivo": exc.motivo, "mensaje": explicar(exc)}


def _resultado_modelos(proveedor: str, modelos: list[dict], base_url: str | None) -> dict:
    return {
        "ok": True,
        "proveedor": proveedor,
        "nombre": NOMBRES_PROVEEDOR[proveedor],
        "modelos": modelos,
        "modelo_sugerido": elegir_modelo(proveedor, modelos),
        "base_url": base_url or "",
        "pasos": [
            f"Proveedor identificado: {NOMBRES_PROVEEDOR[proveedor]}.",
            "Llave validada con la API oficial del proveedor.",
            f"Modelos disponibles para esta llave: {len(modelos)}.",
        ],
    }


def _listar_para(proveedor: str, llave: str, url: str | None) -> dict:
    try:
        modelos = listar_modelos(proveedor, llave, url, get_settings().ai_timeout_seconds)
    except IAError as exc:
        return _fallo(exc)
    if not modelos:
        return _fallo(IAError(MOTIVOS["sin_modelos"], motivo="sin_modelos"))
    return _resultado_modelos(proveedor, modelos, url)


@router.post("/detectar")
def detectar(body: DeteccionIn, _dev: User = Depends(require_desarrollador), db: Session = Depends(get_db)):
    """Identifica el proveedor de la llave consultando las APIs oficiales. No guarda nada."""
    direccion = body.base_url.strip()
    if direccion:
        # Servicio compatible con OpenAI indicado por el usuario: no hay nada que adivinar.
        try:
            url = validar_base_url(direccion)
        except ValueError as exc:
            return {"ok": False, "motivo": "direccion", "mensaje": str(exc)}
        return _listar_para("openai", _llave_para(db, body.llave, "openai"), url)
    llave = _llave_para(db, body.llave, None)
    if not llave:
        raise HTTPException(status_code=422, detail="Escriba la API Key para detectar el proveedor.")
    try:
        deteccion = detectar_proveedor(llave, get_settings().ai_timeout_seconds)
    except IAError as exc:
        return _fallo(exc)
    return _resultado_modelos(deteccion.proveedor, deteccion.modelos, None)


@router.post("/modelos")
def modelos(body: ModelosIn, _dev: User = Depends(require_desarrollador), db: Session = Depends(get_db)):
    """Vuelve a consultar los modelos del proveedor indicado (botón Actualizar modelos)."""
    url = None
    if body.proveedor == "openai":
        try:
            url = validar_base_url(body.base_url.strip() or BASE_URL_OPENAI_POR_DEFECTO)
        except ValueError as exc:
            return {"ok": False, "motivo": "direccion", "mensaje": str(exc)}
    llave = _llave_para(db, body.llave, body.proveedor)
    sin_llave_permitida = body.proveedor == "openai" and urlparse(url).hostname != "api.openai.com"
    if not llave and not sin_llave_permitida:
        return {"ok": False, "motivo": "llave_invalida", "mensaje": "Escriba la API Key para consultar los modelos."}
    return _listar_para(body.proveedor, llave, url)


@router.post("/probar")
def probar(
    body: ConfiguracionIAIn,
    desarrollador: User = Depends(require_desarrollador),
    db: Session = Depends(get_db),
):
    """Hace una solicitud real con el modelo elegido. No guarda nada; si la llave va vacía usa la guardada."""
    modelo = body.modelo.strip()
    url = None
    if body.proveedor == "openai":
        try:
            url = validar_base_url(body.base_url.strip() or BASE_URL_OPENAI_POR_DEFECTO)
        except ValueError as exc:
            return {"ok": False, "motivo": "direccion", "mensaje": str(exc)}
    if not modelo:
        return {"ok": False, "motivo": "modelo_no_disponible", "mensaje": "Elija o escriba un modelo antes de probar."}
    llave = _llave_para(db, body.llave, body.proveedor)
    sin_llave_permitida = body.proveedor == "openai" and urlparse(url).hostname != "api.openai.com"
    if not llave and not sin_llave_permitida:
        return {"ok": False, "motivo": "llave_invalida", "mensaje": "Escriba la API Key antes de probar la conexión."}
    try:
        probar_conexion(body.proveedor, llave, modelo, url, get_settings().ai_timeout_seconds)
    except IAError as exc:
        registrar(db, desarrollador.id, "ia.configuracion_fallida", body.proveedor)
        return _fallo(exc)
    registrar(db, desarrollador.id, "ia.configuracion_probada", body.proveedor)
    return {"ok": True, "mensaje": f"La conexión funciona con el modelo {modelo}."}


@router.post("/llave/probar")
def probar_guardada(desarrollador: User = Depends(require_desarrollador), db: Session = Depends(get_db)):
    """Prueba la configuración guardada del servidor."""
    fila = db.get(ConfiguracionGuardada, 1)
    if fila is None or not fila.proveedor or not fila.modelo:
        raise HTTPException(status_code=422, detail="Primero guarde la configuración de IA.")
    return probar(
        ConfiguracionIAIn(proveedor=fila.proveedor, modelo=fila.modelo, llave="", base_url=fila.base_url or ""),
        desarrollador,
        db,
    )


# ---------- Asistente y planeación (cualquier cuenta autorizada) ----------

@router.get("/historial")
def historial(usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    mensajes = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == usuario.id)
        .order_by(ChatMessage.id.desc())
        .limit(50)
        .all()
    )
    return [{"rol": m.rol, "contenido": m.contenido} for m in reversed(mensajes)]


@router.post("/chat")
def chat(body: MensajeIn, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    proveedor = obtener_proveedor(usuario)
    if isinstance(proveedor, SinProveedor):
        return {"estado": "ia_no_configurada", "respuesta": None, "mensaje": MENSAJE_SIN_IA}

    db.add(ChatMessage(user_id=usuario.id, rol="usuario", contenido=body.mensaje))
    db.commit()
    try:
        bruto = proveedor.responder(body.mensaje, sistema=SISTEMA_ALCANCE, max_tokens=900)
    except IAError:
        registrar(db, usuario.id, "ia.error", proveedor.nombre)
        raise HTTPException(
            status_code=503,
            detail="El servicio de IA no respondió. Intente de nuevo en unos minutos.",
        )
    en_alcance, texto = interpretar_alcance(bruto)
    if not en_alcance:
        # Se guarda el mismo mensaje que ve el usuario; la respuesta del modelo no se muestra ni se guarda.
        db.add(ChatMessage(user_id=usuario.id, rol="asistente", contenido=MENSAJE_FUERA_DE_ALCANCE))
        db.commit()
        registrar(db, usuario.id, "ia.fuera_de_alcance", f"caracteres={len(body.mensaje)}")
        return {"estado": "fuera_de_alcance", "respuesta": MENSAJE_FUERA_DE_ALCANCE}
    db.add(ChatMessage(user_id=usuario.id, rol="asistente", contenido=texto))
    db.commit()
    registrar(db, usuario.id, "ia.consulta", f"caracteres={len(body.mensaje)}")
    return {"estado": "ok", "respuesta": texto}


class SugerenciaIn(BaseModel):
    accion: str = Field(min_length=1, max_length=40)
    campo: str = Field(min_length=1, max_length=40)
    planeacion_id: int | None = Field(default=None, gt=0)
    group_id: int | None = Field(default=None, gt=0)
    asignatura: str = Field(default="", max_length=80)
    titulo: str = Field(default="", max_length=160)
    temas: list[str] = Field(default_factory=list, max_length=30)
    texto_actual: str = Field(default="", max_length=4000)


@router.get("/planeacion/acciones")
def acciones(usuario: User = Depends(get_current_user)):
    """Acciones de IA disponibles por campo. El editor las muestra; el backend las valida."""
    return acciones_publicas()


@router.post("/planeacion/sugerir")
def sugerir(body: SugerenciaIn, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Propone texto para un campo de la planeación. No guarda nada: el docente decide."""
    if body.planeacion_id is not None:
        planeacion = db.get(Planeacion, body.planeacion_id)
        if planeacion is None or planeacion.owner_id != usuario.id:
            raise HTTPException(status_code=404, detail="Planeación no encontrada")
        exigir_membresia(db, usuario, planeacion.institucion_id)
        grupo = planeacion.grupo
        contexto = {
            "asignatura": planeacion.asignatura,
            "titulo": planeacion.titulo,
            "temas": list(planeacion.temas or []),
        }
    elif body.group_id is not None:
        grupo = grupo_propio(db, usuario, body.group_id)
        exigir_membresia(db, usuario, grupo.institucion_id)
        contexto = {"asignatura": body.asignatura.strip(), "titulo": body.titulo.strip(), "temas": body.temas}
    else:
        raise HTTPException(status_code=422, detail="Indique la planeación o el grupo")

    accion = buscar_accion(body.campo, body.accion)
    if accion is None:
        raise HTTPException(status_code=422, detail="Esa acción no aplica a esta sección")
    if accion.requiere_texto and not body.texto_actual.strip():
        raise HTTPException(status_code=422, detail="Escriba o pegue primero el texto que quiere mejorar")

    proveedor = obtener_proveedor(usuario)
    if isinstance(proveedor, SinProveedor):
        return {"estado": "ia_no_configurada", "sugerencias": [], "mensaje": MENSAJE_SIN_IA}

    mensaje = construir_mensaje(
        {"nivel": grupo.nivel, "grupo": grupo.nombre, "institucion": grupo.institucion.nombre, **contexto},
        body.campo,
        accion,
        body.texto_actual,
    )
    try:
        texto = proveedor.responder(mensaje, sistema=SISTEMA_PLANEACION, max_tokens=900)
    except IAError:
        registrar(db, usuario.id, "ia.error", proveedor.nombre)
        raise HTTPException(
            status_code=503,
            detail="El servicio de IA no respondió. Intente de nuevo en unos minutos.",
        )
    sugerencias = interpretar(texto, accion)
    registrar(db, usuario.id, "ia.planeacion", f"{accion.id}:{body.campo}")
    return {
        "estado": "ok" if sugerencias else "sin_resultado",
        "sugerencias": sugerencias,
        "mensaje": None if sugerencias else "La IA no propuso sugerencias utilizables. Intente de nuevo.",
    }
