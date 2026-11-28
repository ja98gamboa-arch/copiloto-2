"""Envío de correos de verificación y recuperación. Usa el servidor SMTP configurado en el .env."""

import smtplib
import ssl
from email.message import EmailMessage

from .config import get_settings


class CorreoNoDisponible(Exception):
    """El servidor de correo no está configurado o no respondió."""


def correo_configurado() -> bool:
    s = get_settings()
    return bool(s.smtp_host and s.smtp_remitente)


def enviar_correo(destino: str, asunto: str, texto: str) -> None:
    s = get_settings()
    if not correo_configurado():
        raise CorreoNoDisponible()
    mensaje = EmailMessage()
    mensaje["From"] = s.smtp_remitente
    mensaje["To"] = destino
    mensaje["Subject"] = asunto
    mensaje.set_content(texto)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as servidor:
            if s.smtp_starttls:
                servidor.starttls(context=ssl.create_default_context())
            if s.smtp_usuario:
                servidor.login(s.smtp_usuario, s.smtp_clave)
            servidor.send_message(mensaje)
    except (smtplib.SMTPException, OSError) as exc:
        raise CorreoNoDisponible() from exc
