import os
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..audit import registrar
from ..config import get_settings
from ..correo import CorreoNoDisponible, correo_configurado, enviar_correo
from ..cuentas import (
    asegurar_espacio_personal,
    consumir_token_cuenta,
    crear_token_cuenta,
    es_correo,
    normalizar_correo,
)
from ..db import get_db
from ..deps import get_current_user, require_admin
from ..limite import intentos_login, intentos_recuperacion, intentos_registro
from ..models import Institucion, Membresia, User
from ..security import create_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

PATRON_USUARIO = r"^[A-Za-z0-9_.-]+$"
PLANTILLAS = Literal["institucional", "minimalista", "academico", "moderno", "creativo", "clasico"]
MENSAJE_SIN_CORREO = "El envío de correos no está configurado en este servidor. Pida a quien administra la aplicación que lo configure."
MENSAJE_ENVIADO = "Si el correo está registrado, recibirá un código en unos minutos. Revise también la carpeta de spam."


class Credenciales(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=PATRON_USUARIO)
    password: str = Field(min_length=8, max_length=128)


class NuevoUsuario(Credenciales):
    role: Literal["docente", "admin"] = "docente"
    institucion_id: int | None = Field(default=None, gt=0)
    rol_institucional: Literal["director", "docente"] = "docente"


class RegistroIn(BaseModel):
    nombre_completo: str = Field(min_length=3, max_length=120)
    correo: str = Field(min_length=6, max_length=120)
    username: str = Field(min_length=3, max_length=50, pattern=PATRON_USUARIO)
    password: str = Field(min_length=8, max_length=128)
    password_confirmacion: str = Field(min_length=1, max_length=128)
    acepta_aviso: bool = False


class InicioSesionIn(BaseModel):
    """Acepta el nombre de usuario o el correo electrónico."""

    username: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=1, max_length=128)


class PerfilIn(BaseModel):
    nombre_completo: str = Field(min_length=3, max_length=120)
    correo: str = Field(min_length=6, max_length=120)


class CambiarClaveIn(BaseModel):
    clave_actual: str = Field(min_length=1, max_length=128)
    clave_nueva: str = Field(min_length=8, max_length=128)
    confirmacion: str = Field(min_length=1, max_length=128)


class PreferenciasIn(BaseModel):
    plantilla_predeterminada: PLANTILLAS = "institucional"


class CorreoRecuperacionIn(BaseModel):
    correo: str = Field(min_length=6, max_length=120)


class CodigoIn(BaseModel):
    codigo: str = Field(min_length=10, max_length=80)


class RecuperarIn(CodigoIn):
    clave_nueva: str = Field(min_length=8, max_length=128)
    confirmacion: str = Field(min_length=1, max_length=128)


def _usuario_a_dict(usuario: User) -> dict:
    """Datos de la propia cuenta. El administrador no recibe estos datos de otras cuentas."""
    return {
        "id": usuario.id,
        "username": usuario.username,
        "role": usuario.role,
        "nombre_completo": usuario.nombre_completo or "",
        "correo": usuario.correo or "",
        "correo_verificado": bool(usuario.correo_verificado),
    }


def _respuesta_token(usuario: User) -> dict:
    return {
        "access_token": create_token(usuario.id, usuario.role),
        "token_type": "bearer",
        "usuario": _usuario_a_dict(usuario),
    }


def _ip(request: Request) -> str:
    return request.client.host if request.client else "desconocida"


@router.get("/estado")
def estado(db: Session = Depends(get_db)):
    return {"inicializado": db.query(User).count() > 0}


@router.post("/registro-inicial", status_code=201)
def registro_inicial(body: Credenciales, db: Session = Depends(get_db)):
    """Crea el primer administrador. Solo funciona si la base de datos está vacía."""
    if db.query(User).count() > 0:
        raise HTTPException(status_code=409, detail="El sistema ya fue inicializado")
    usuario = User(username=body.username, password_hash=hash_password(body.password), role="admin")
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    asegurar_espacio_personal(db, usuario)
    registrar(db, usuario.id, "auth.registro_inicial", "")
    return _respuesta_token(usuario)


@router.post("/registro", status_code=201)
def registro(body: RegistroIn, request: Request, db: Session = Depends(get_db)):
    """Registro público: no requiere aprobación ni institución.

    La primera cuenta de un servidor nuevo recibe el rol de administrador técnico. Las demás son
    cuentas individuales. Cada cuenta obtiene su propio espacio de trabajo.
    """
    clave_ip = f"ip:{_ip(request)}"
    if intentos_registro.bloqueado(clave_ip, 10, 15 * 60):
        raise HTTPException(status_code=429, detail="Demasiados registros desde esta conexión. Intente más tarde.")
    intentos_registro.registrar_fallo(clave_ip, 15 * 60)

    if not body.acepta_aviso:
        raise HTTPException(status_code=422, detail="Debe aceptar el aviso de privacidad para crear la cuenta.")
    if body.password != body.password_confirmacion:
        raise HTTPException(status_code=422, detail="La contraseña y su confirmación no coinciden.")
    correo = normalizar_correo(body.correo)
    if not es_correo(correo):
        raise HTTPException(status_code=422, detail="Escriba un correo electrónico válido.")
    nombre = body.nombre_completo.strip()
    if len(nombre) < 3:
        raise HTTPException(status_code=422, detail="Escriba su nombre completo.")
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(status_code=409, detail="Ese nombre de usuario ya existe")
    if db.query(User).filter(User.correo == correo).first():
        raise HTTPException(status_code=409, detail="Ya existe una cuenta con ese correo")

    primera_cuenta = db.query(User).count() == 0
    usuario = User(
        username=body.username,
        password_hash=hash_password(body.password),
        role="admin" if primera_cuenta else "docente",
        nombre_completo=nombre,
        correo=correo,
        correo_verificado=False,
        aviso_aceptado_en=datetime.now(timezone.utc),
        preferencias={},
    )
    db.add(usuario)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Ese usuario o correo ya están registrados")
    db.refresh(usuario)
    asegurar_espacio_personal(db, usuario)
    registrar(db, usuario.id, "auth.registro", "primera_cuenta" if primera_cuenta else "")
    return _respuesta_token(usuario)


@router.post("/login")
def login(body: InicioSesionIn, request: Request, db: Session = Depends(get_db)):
    s = get_settings()
    ventana_s = s.login_ventana_minutos * 60
    identificador = body.username.strip()
    clave = f"{_ip(request)}:{identificador.lower()}"

    if intentos_login.bloqueado(clave, s.login_max_intentos, ventana_s):
        raise HTTPException(
            status_code=429,
            detail=f"Demasiados intentos fallidos. Espere {s.login_ventana_minutos} minutos e intente de nuevo.",
        )

    if es_correo(identificador):
        usuario = db.query(User).filter(User.correo == normalizar_correo(identificador)).first()
    else:
        usuario = db.query(User).filter(User.username == identificador).first()
    if usuario is None or not verify_password(usuario.password_hash, body.password):
        intentos_login.registrar_fallo(clave, ventana_s)
        registrar(db, None, "auth.login_fallido", "")
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos")

    intentos_login.limpiar(clave)
    # DESARROLLADOR_INICIAL: en el plan gratuito de Render no hay terminal; al entrar con esa cuenta
    # se le asigna el rol desarrollador. Puede quitarse la variable cuando ya no haga falta.
    if usuario.role != "desarrollador" and os.environ.get("DESARROLLADOR_INICIAL", "").strip() == usuario.username:
        usuario.role = "desarrollador"
        registrar(db, usuario.id, "auth.rol_desarrollador_inicial", "")
    asegurar_espacio_personal(db, usuario)
    registrar(db, usuario.id, "auth.login", "")
    return _respuesta_token(usuario)


@router.get("/me")
def me(usuario: User = Depends(get_current_user)):
    return _usuario_a_dict(usuario)


@router.get("/perfil")
def perfil(usuario: User = Depends(get_current_user)):
    return _usuario_a_dict(usuario)


@router.put("/perfil")
def actualizar_perfil(body: PerfilIn, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    correo = normalizar_correo(body.correo)
    if not es_correo(correo):
        raise HTTPException(status_code=422, detail="Escriba un correo electrónico válido.")
    otro = db.query(User).filter(User.correo == correo, User.id != usuario.id).first()
    if otro is not None:
        raise HTTPException(status_code=409, detail="Ya existe una cuenta con ese correo")
    if correo != (usuario.correo or ""):
        usuario.correo_verificado = False
    usuario.nombre_completo = body.nombre_completo.strip()
    usuario.correo = correo
    db.commit()
    db.refresh(usuario)
    registrar(db, usuario.id, "auth.perfil", "")
    return _usuario_a_dict(usuario)


@router.post("/cambiar-clave")
def cambiar_clave(body: CambiarClaveIn, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(usuario.password_hash, body.clave_actual):
        raise HTTPException(status_code=422, detail="La contraseña actual no es correcta.")
    if body.clave_nueva != body.confirmacion:
        raise HTTPException(status_code=422, detail="La contraseña nueva y su confirmación no coinciden.")
    usuario.password_hash = hash_password(body.clave_nueva)
    db.commit()
    registrar(db, usuario.id, "auth.cambiar_clave", "")
    return {"ok": True}


@router.get("/preferencias")
def leer_preferencias(usuario: User = Depends(get_current_user)):
    guardadas = usuario.preferencias or {}
    return {"plantilla_predeterminada": guardadas.get("plantilla_predeterminada", "institucional")}


@router.put("/preferencias")
def guardar_preferencias(
    body: PreferenciasIn,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    usuario.preferencias = {**(usuario.preferencias or {}), "plantilla_predeterminada": body.plantilla_predeterminada}
    db.commit()
    return {"plantilla_predeterminada": body.plantilla_predeterminada}


@router.post("/verificar-correo/solicitar")
def solicitar_verificacion(usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """La verificación es opcional: confirma que el correo es de la persona. No bloquea el uso de la cuenta."""
    if not usuario.correo:
        raise HTTPException(status_code=422, detail="Primero registre un correo en su perfil.")
    if not correo_configurado():
        raise HTTPException(status_code=503, detail=MENSAJE_SIN_CORREO)
    clave = f"verificar:{usuario.id}"
    if intentos_recuperacion.bloqueado(clave, 5, 15 * 60):
        raise HTTPException(status_code=429, detail="Ya se enviaron varios códigos. Espere unos minutos.")
    intentos_recuperacion.registrar_fallo(clave, 15 * 60)
    codigo = crear_token_cuenta(db, usuario, "verificar_correo", minutos=60)
    try:
        enviar_correo(
            usuario.correo,
            "Verifique su correo en Copiloto Pedagógico",
            f"Su código de verificación es:\n\n{codigo}\n\nVence en 60 minutos. Si no creó una cuenta, ignore este mensaje.",
        )
    except CorreoNoDisponible:
        raise HTTPException(status_code=503, detail=MENSAJE_SIN_CORREO)
    return {"ok": True, "mensaje": "Enviamos el código a su correo."}


@router.post("/verificar-correo/confirmar")
def confirmar_verificacion(body: CodigoIn, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dueno = consumir_token_cuenta(db, body.codigo, "verificar_correo")
    if dueno is None or dueno.id != usuario.id:
        raise HTTPException(status_code=422, detail="El código no es válido o ya venció.")
    usuario.correo_verificado = True
    db.commit()
    registrar(db, usuario.id, "auth.correo_verificado", "")
    return _usuario_a_dict(usuario)


@router.post("/recuperar/solicitar")
def solicitar_recuperacion(body: CorreoRecuperacionIn, request: Request, db: Session = Depends(get_db)):
    """Responde igual exista o no la cuenta, para no revelar qué correos están registrados."""
    if not correo_configurado():
        raise HTTPException(status_code=503, detail=MENSAJE_SIN_CORREO)
    clave = f"ip:{_ip(request)}"
    if intentos_recuperacion.bloqueado(clave, 5, 15 * 60):
        raise HTTPException(status_code=429, detail="Demasiadas solicitudes. Intente más tarde.")
    intentos_recuperacion.registrar_fallo(clave, 15 * 60)

    correo = normalizar_correo(body.correo)
    usuario = db.query(User).filter(User.correo == correo).first() if es_correo(correo) else None
    if usuario is not None:
        codigo = crear_token_cuenta(db, usuario, "recuperar_clave", minutos=30)
        try:
            enviar_correo(
                usuario.correo,
                "Recuperación de contraseña en Copiloto Pedagógico",
                f"Su código para crear una contraseña nueva es:\n\n{codigo}\n\nVence en 30 minutos. "
                "Si no lo solicitó, ignore este mensaje: su contraseña no cambia.",
            )
        except CorreoNoDisponible:
            registrar(db, usuario.id, "auth.recuperar_fallido", "")
    return {"ok": True, "mensaje": MENSAJE_ENVIADO}


@router.post("/recuperar/confirmar")
def confirmar_recuperacion(body: RecuperarIn, db: Session = Depends(get_db)):
    if body.clave_nueva != body.confirmacion:
        raise HTTPException(status_code=422, detail="La contraseña nueva y su confirmación no coinciden.")
    usuario = consumir_token_cuenta(db, body.codigo, "recuperar_clave")
    if usuario is None:
        raise HTTPException(status_code=422, detail="El código no es válido o ya venció.")
    usuario.password_hash = hash_password(body.clave_nueva)
    db.commit()
    registrar(db, usuario.id, "auth.recuperar_clave", "")
    return {"ok": True}


@router.post("/usuarios", status_code=201)
def crear_usuario(
    body: NuevoUsuario,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Alta manual por el administrador. El registro público no necesita esta ruta."""
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(status_code=409, detail="Ese nombre de usuario ya existe")
    if body.institucion_id is not None:
        institucion = db.get(Institucion, body.institucion_id)
        if institucion is None or not institucion.activa or institucion.tipo != "institucional":
            raise HTTPException(status_code=422, detail="La institución no existe o está desactivada")

    usuario = User(username=body.username, password_hash=hash_password(body.password), role=body.role)
    db.add(usuario)
    db.flush()
    if body.institucion_id is not None:
        db.add(Membresia(user_id=usuario.id, institucion_id=body.institucion_id, rol=body.rol_institucional))
    db.commit()
    db.refresh(usuario)
    asegurar_espacio_personal(db, usuario)
    registrar(db, admin.id, "auth.usuario_creado", f"id={usuario.id}:{usuario.role}")
    return {"id": usuario.id, "username": usuario.username, "role": usuario.role}


@router.get("/usuarios")
def listar_usuarios(_admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Solo nombre de usuario y rol. El administrador no ve correos, nombres ni contenido de las cuentas."""
    return [
        {"id": u.id, "username": u.username, "role": u.role}
        for u in db.query(User).order_by(User.username).all()
    ]