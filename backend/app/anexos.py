"""Anexos de una planeación: materiales de clase que se muestran al final del documento."""

from sqlalchemy.orm import Session

from .models import AnexoPlaneacion, ClaseMaterial, Planeacion

MAX_ANEXOS = 10
EXTRACTO_CARACTERES = 1200


def _extracto(texto: str) -> str:
    limpio = " ".join(texto.split())
    if len(limpio) <= EXTRACTO_CARACTERES:
        return limpio
    return limpio[:EXTRACTO_CARACTERES].rstrip() + "…"


def materiales_anexos(db: Session, p: Planeacion) -> list[ClaseMaterial]:
    filas = (
        db.query(AnexoPlaneacion, ClaseMaterial)
        .join(ClaseMaterial, ClaseMaterial.id == AnexoPlaneacion.material_id)
        .filter(AnexoPlaneacion.planeacion_id == p.id)
        .order_by(AnexoPlaneacion.orden)
        .all()
    )
    return [material for _, material in filas]


def resumen_anexo(material: ClaseMaterial) -> dict:
    return {
        "id": material.id,
        "nombre": material.nombre,
        "asignatura": material.asignatura,
        "tipo": material.tipo,
        "caracteres": material.caracteres,
        "extracto": _extracto(material.texto),
    }


def secciones_anexos(db: Session, p: Planeacion) -> list[dict]:
    """Sección final del documento con los anexos. Vacía si la planeación no tiene anexos."""
    materiales = materiales_anexos(db, p)
    if not materiales:
        return []
    parrafos = []
    for numero, material in enumerate(materiales, start=1):
        parrafos.append(f"Anexo {numero}. {material.nombre} ({material.asignatura}, {material.tipo.upper()})")
        parrafos.append(_extracto(material.texto))
    parrafos.append("El texto completo de cada anexo está en Materiales de clase.")
    return [{"clave": "anexos", "titulo": "Anexos", "parrafos": parrafos, "items": [], "tabla": [], "pendientes": []}]
