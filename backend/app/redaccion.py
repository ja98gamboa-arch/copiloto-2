"""Convierte la planeación en un documento redactado y estructurado.

Dos modalidades:
- manual: usa solo lo que escribió el docente. Lo que falta se marca como pendiente.
- ia: la IA redacta con esos mismos datos y marca lo que falta. Si la respuesta no sale
  en el formato esperado, se usa la modalidad manual y se avisa al docente.

Ninguna modalidad agrega datos institucionales, curriculares ni normativos.
"""

import json
import re

from .ai.provider import IAError, SinProveedor, obtener_proveedor

MODOS = ("manual", "ia")

PENDIENTE = "[Pendiente: {}]"

# Claves de sección en el orden del documento.
SECCIONES = [
    ("introduccion", "Introducción"),
    ("proposito", "Propósito educativo"),
    ("objetivos", "Objetivos de aprendizaje"),
    ("desarrollo", "Desarrollo de los temas"),
    ("actividades", "Actividades de inicio, desarrollo y cierre"),
    ("estrategias", "Estrategias didácticas"),
    ("recursos", "Recursos y materiales"),
    ("evaluacion", "Evaluación"),
    ("observaciones", "Observaciones y adecuaciones"),
]

# Campos obligatorios para una planeación completa. Si faltan, se marcan como pendientes.
OBLIGATORIOS = {
    "proposito": "propósito educativo",
    "objetivos": "objetivos de aprendizaje",
    "temas": "temas",
    "actividades": "actividades",
    "estrategias": "estrategias didácticas",
    "recursos": "recursos y materiales",
    "criterios_evaluacion": "criterios de evaluación",
}

ETAPAS = [("inicio", "Inicio"), ("desarrollo", "Desarrollo"), ("cierre", "Cierre")]


def _fecha(valor) -> str:
    return valor.isoformat() if valor else "Sin fecha"


def datos_generales(p, responsable: str) -> list[tuple[str, str]]:
    return [
        ("Institución", p.grupo.institucion.nombre),
        ("Grupo", p.grupo.nombre),
        ("Asignatura", p.asignatura),
        ("Responsable", responsable),
        ("Fecha de inicio", _fecha(p.fecha_inicio)),
        ("Fecha de fin", _fecha(p.fecha_fin)),
        ("Duración", f"{p.duracion_sesiones} sesiones" if p.duracion_sesiones else "Sin definir"),
        ("Estado", "Terminada" if p.estado == "terminada" else "Borrador"),
    ]


def _lista(valor) -> list[str]:
    if not valor:
        return []
    if isinstance(valor, list):
        return [str(v).strip() for v in valor if str(v).strip()]
    return [linea.strip() for linea in str(valor).splitlines() if linea.strip()]


def _texto(valor) -> str:
    return "\n".join(_lista(valor))


def _seccion(clave: str, titulo: str, parrafos=None, items=None, tabla=None, pendientes=None) -> dict:
    return {
        "clave": clave,
        "titulo": titulo,
        "parrafos": parrafos or [],
        "items": items or [],
        "tabla": tabla or [],
        "pendientes": pendientes or [],
    }


def _faltantes(p) -> dict[str, str]:
    """Campos obligatorios vacíos, con el nombre que se muestra al docente."""
    faltan = {}
    for campo, nombre in OBLIGATORIOS.items():
        valor = p.actividades if campo == "actividades" else getattr(p, campo)
        if campo == "actividades":
            vacio = not any((valor or {}).get(clave) for clave, _ in ETAPAS)
        else:
            vacio = not _lista(valor)
        if vacio:
            faltan[campo] = nombre
    return faltan


def construir_manual(p, responsable: str) -> list[dict]:
    faltan = _faltantes(p)
    temas = _lista(p.temas)
    actividades = p.actividades or {}

    introduccion = (
        f"Esta planeación corresponde a la asignatura de {p.asignatura} para el grupo {p.grupo.nombre}, "
        f"de la institución {p.grupo.institucion.nombre}. "
    )
    if p.duracion_sesiones:
        introduccion += f"Se desarrollará en {p.duracion_sesiones} sesiones. "
    if temas:
        introduccion += "Aborda los siguientes temas: " + ", ".join(temas) + "."
    else:
        introduccion = introduccion.rstrip()

    filas_actividades = [
        [etiqueta, "\n".join("• " + a for a in _lista(actividades.get(clave)))]
        for clave, etiqueta in ETAPAS
        if _lista(actividades.get(clave))
    ]

    secciones = [
        _seccion("datos", "Datos generales", tabla=[list(par) for par in datos_generales(p, responsable)]),
        _seccion("introduccion", "Introducción", parrafos=[introduccion]),
        _seccion(
            "proposito", "Propósito educativo",
            parrafos=[_texto(p.proposito)] if _lista(p.proposito) else [],
            pendientes=["propósito educativo"] if "proposito" in faltan else [],
        ),
        _seccion(
            "objetivos", "Objetivos de aprendizaje",
            items=_lista(p.objetivos) + _lista(p.aprendizajes_esperados),
            pendientes=["objetivos de aprendizaje"] if "objetivos" in faltan else [],
        ),
        _seccion(
            "desarrollo", "Desarrollo de los temas",
            items=temas,
            parrafos=_lista(p.contenidos),
            pendientes=["temas"] if "temas" in faltan else [],
        ),
        _seccion(
            "actividades", "Actividades de inicio, desarrollo y cierre",
            tabla=[["Momento", "Actividades"]] + filas_actividades if filas_actividades else [],
            pendientes=["actividades"] if "actividades" in faltan else [],
        ),
        _seccion(
            "estrategias", "Estrategias didácticas",
            items=_lista(p.estrategias),
            pendientes=["estrategias didácticas"] if "estrategias" in faltan else [],
        ),
        _seccion(
            "recursos", "Recursos y materiales",
            items=_lista(p.recursos),
            pendientes=["recursos y materiales"] if "recursos" in faltan else [],
        ),
        _seccion(
            "evaluacion", "Evaluación",
            items=_lista(p.criterios_evaluacion) + _lista(p.instrumentos),
            pendientes=["criterios de evaluación"] if "criterios_evaluacion" in faltan else [],
        ),
        _seccion(
            "observaciones", "Observaciones y adecuaciones",
            parrafos=[t for t in [_texto(p.observaciones), _texto(p.adecuaciones)] if t],
        ),
    ]
    return secciones


def _pedir_redaccion(p, responsable: str, usuario=None) -> dict:
    datos = {
        "institucion": p.grupo.institucion.nombre,
        "grupo": p.grupo.nombre,
        "asignatura": p.asignatura,
        "titulo": p.titulo,
        "responsable": responsable,
        "duracion_sesiones": p.duracion_sesiones,
        "temas": _lista(p.temas),
        "proposito": _texto(p.proposito),
        "objetivos": _lista(p.objetivos),
        "aprendizajes_esperados": _lista(p.aprendizajes_esperados),
        "contenidos": _texto(p.contenidos),
        "actividades": {clave: _lista((p.actividades or {}).get(clave)) for clave, _ in ETAPAS},
        "estrategias": _lista(p.estrategias),
        "recursos": _lista(p.recursos),
        "criterios_evaluacion": _lista(p.criterios_evaluacion),
        "instrumentos": _lista(p.instrumentos),
        "observaciones": _texto(p.observaciones),
        "adecuaciones": _texto(p.adecuaciones),
    }
    sistema = (
        "Eres un asistente de redacción pedagógica en español formal. Redacta el contenido de una planeación "
        "docente usando SOLO los datos del mensaje. No inventes datos institucionales, curriculares ni normativos "
        "(planes de estudio, normas, claves, fechas, grados o autoridades). Si falta un dato necesario, escribe "
        "exactamente [Pendiente: nombre del dato]. No asignes calificaciones. "
        "Responde solo con JSON, sin texto antes ni después, con esta forma: "
        '{"secciones": [{"clave": "introduccion|proposito|objetivos|desarrollo|actividades|estrategias|recursos|evaluacion|observaciones", '
        '"parrafos": ["..."], "items": ["..."]}]}. Incluye una sección por clave.'
    )
    proveedor = obtener_proveedor(usuario)
    if isinstance(proveedor, SinProveedor):
        raise IAError("La IA no está configurada")
    texto = proveedor.responder(json.dumps(datos, ensure_ascii=False), sistema=sistema, max_tokens=3000)
    limpio = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto.strip())
    try:
        return json.loads(limpio)
    except ValueError as exc:
        raise IAError("La respuesta de la IA no tiene el formato esperado") from exc


def construir_con_ia(p, responsable: str, usuario=None) -> list[dict]:
    """Usa la IA para redactar y valida que la respuesta tenga la forma esperada."""
    respuesta = _pedir_redaccion(p, responsable, usuario)
    secciones_ia = respuesta.get("secciones") if isinstance(respuesta, dict) else None
    if not isinstance(secciones_ia, list):
        raise IAError("La respuesta de la IA no tiene secciones")

    claves_validas = {clave for clave, _ in SECCIONES}
    por_clave = {}
    for s in secciones_ia:
        if not isinstance(s, dict) or s.get("clave") not in claves_validas:
            continue
        parrafos = [str(x).strip()[:2000] for x in s.get("parrafos", []) if str(x).strip()]
        items = [str(x).strip()[:600] for x in s.get("items", []) if str(x).strip()]
        por_clave[s["clave"]] = (parrafos, items)

    secciones = construir_manual(p, responsable)  # datos generales y tabla de actividades siempre desde los datos
    for seccion in secciones:
        if seccion["clave"] in por_clave and seccion["clave"] != "datos":
            parrafos, items = por_clave[seccion["clave"]]
            if seccion["clave"] == "actividades":
                continue  # la tabla de actividades se mantiene exacta, sin reescribirla
            seccion["parrafos"] = parrafos or seccion["parrafos"]
            seccion["items"] = items or seccion["items"]
    return secciones


def generar(p, responsable: str, modo: str, usuario=None) -> dict:
    if modo not in MODOS:
        raise ValueError("Modo no válido")
    if modo == "manual":
        return {"modo": "manual", "aviso": "", "secciones": construir_manual(p, responsable)}
    try:
        return {"modo": "ia", "aviso": "Documento redactado con IA. Revise el contenido antes de usarlo.",
                "secciones": construir_con_ia(p, responsable, usuario)}
    except IAError as exc:
        return {"modo": "manual",
                "aviso": f"No se usó la IA ({exc}). El documento se generó solo con los datos escritos.",
                "secciones": construir_manual(p, responsable)}


# ---------- Documento editado por el docente ----------

# Secciones con tabla generada desde los campos de la planeación. No se editan como texto.
SECCIONES_CON_TABLA = {"datos", "actividades"}
SECCIONES_EDITABLES = {clave for clave, _ in SECCIONES} - {"actividades"}


def orden_base(p, responsable: str) -> list[str]:
    return [s["clave"] for s in construir_manual(p, responsable)]


def validar_edicion(orden: list[str], textos: dict, p, responsable: str) -> None:
    """Lanza ValueError si el orden o los textos no corresponden a este documento."""
    base = orden_base(p, responsable)
    if sorted(orden) != sorted(base) or len(set(orden)) != len(orden):
        raise ValueError("El orden de las secciones no coincide con el documento.")
    if not set(textos) <= SECCIONES_EDITABLES:
        raise ValueError("Hay secciones que no se pueden editar como texto.")
    faltan = {c for c in orden if c in SECCIONES_EDITABLES} - set(textos)
    if faltan:
        raise ValueError("Falta el texto de alguna sección.")


def documento_actual(p, responsable: str, modo: str, guardado: dict | None, usuario=None) -> dict:
    """Documento para mostrar y exportar. Usa el texto editado si existe; si no, el generado."""
    if not guardado:
        return {**generar(p, responsable, modo, usuario), "editado": False}

    tablas = {s["clave"]: s for s in construir_manual(p, responsable)}
    secciones = []
    for clave in guardado["orden"]:
        if clave in SECCIONES_CON_TABLA:
            secciones.append(tablas[clave])
            continue
        texto = guardado["textos"].get(clave)
        if texto is None:
            continue
        secciones.append(_seccion(
            clave, texto["titulo"],
            parrafos=texto.get("parrafos", []),
            items=texto.get("items", []),
            pendientes=texto.get("pendientes", []),
        ))
    return {"modo": "manual", "aviso": "", "secciones": secciones, "editado": True}


def textos_iniciales(documento: dict) -> dict:
    """Convierte un documento generado en el formato que guarda la edición."""
    return {
        s["clave"]: {"titulo": s["titulo"], "parrafos": s["parrafos"], "items": s["items"], "pendientes": s["pendientes"]}
        for s in documento["secciones"]
        if s["clave"] in SECCIONES_EDITABLES
    }
