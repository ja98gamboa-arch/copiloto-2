from datetime import date, datetime, timezone

from sqlalchemy import (
    Text,
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    # docente | admin | desarrollador. El desarrollador configura la IA del servidor; nunca se asigna desde la app.
    role: Mapped[str] = mapped_column(String(20), default="docente")
    nombre_completo: Mapped[str | None] = mapped_column(String(120), nullable=True)
    correo: Mapped[str | None] = mapped_column(String(120), unique=True, index=True, nullable=True)
    correo_verificado: Mapped[bool] = mapped_column(Boolean, default=False)
    aviso_aceptado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    preferencias: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)


class ConfiguracionIA(Base):
    """Configuración única de IA del servidor. La usan todas las cuentas; solo el desarrollador la cambia.

    La llave se guarda cifrada (cifrado.py). Ninguna respuesta de la API la devuelve completa.
    """

    __tablename__ = "configuracion_ia"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)  # siempre 1
    proveedor: Mapped[str] = mapped_column(String(30), default="")  # anthropic | gemini | openai
    modelo: Mapped[str] = mapped_column(String(120), default="")
    base_url: Mapped[str | None] = mapped_column(String(300), nullable=True)  # solo servicios compatibles con OpenAI
    llave: Mapped[str | None] = mapped_column(Text, nullable=True)  # cifrada en reposo (prefijo v1:)
    activo: Mapped[bool] = mapped_column(Boolean, default=False)
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora, onupdate=_ahora)
    actualizado_por: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)


class Institucion(Base):
    """Escuela o centro educativo. Sus grupos y registros pertenecen solo a ella.

    tipo="personal" es el espacio de trabajo individual de cada cuenta. Permite trabajar
    sin institución y mantiene la relación obligatoria grupo -> institución del modelo.
    """

    __tablename__ = "instituciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120), unique=True)
    activa: Mapped[bool] = mapped_column(Boolean, default=True)
    tipo: Mapped[str] = mapped_column(String(20), default="institucional")  # institucional | personal
    propietario_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)


class TokenCuenta(Base):
    """Código de un solo uso para verificar el correo o recuperar la contraseña. Se guarda solo su huella."""

    __tablename__ = "tokens_cuenta"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    proposito: Mapped[str] = mapped_column(String(30))  # verificar_correo | recuperar_clave
    huella: Mapped[str] = mapped_column(String(64), index=True)
    expira_en: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    usado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)


class Invitacion(Base):
    """Código para unirse a una institución. Lo crea un director y puede tener vencimiento y límite de usos."""

    __tablename__ = "invitaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    institucion_id: Mapped[int] = mapped_column(ForeignKey("instituciones.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    rol: Mapped[str] = mapped_column(String(20), default="docente")  # director | docente
    creado_por: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expira_en: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    usos_max: Mapped[int] = mapped_column(Integer, default=25)
    usos: Mapped[int] = mapped_column(Integer, default=0)
    activa: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)


class Membresia(Base):
    """Asigna a un usuario a una institución con un rol: director o docente."""

    __tablename__ = "membresias"
    __table_args__ = (UniqueConstraint("user_id", "institucion_id", name="uq_usuario_institucion"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    institucion_id: Mapped[int] = mapped_column(ForeignKey("instituciones.id"), index=True)
    rol: Mapped[str] = mapped_column(String(20), default="docente")  # director | docente

    usuario: Mapped["User"] = relationship()
    institucion: Mapped["Institucion"] = relationship()


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    institucion_id: Mapped[int] = mapped_column(ForeignKey("instituciones.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(40))
    nivel: Mapped[str] = mapped_column(String(30))
    horario: Mapped[str] = mapped_column(String(120), default="")
    numero_alumnos: Mapped[int] = mapped_column(Integer, default=0)
    recursos: Mapped[str] = mapped_column(Text, default="")
    # Días de clase como números de semana: 0 = lunes ... 6 = domingo.
    dias_clase: Mapped[list] = mapped_column(JSON, default=list)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)

    institucion: Mapped["Institucion"] = relationship()

    # Al borrar un grupo se borran sus alumnos, actividades y evaluaciones.
    # SQLite no aplica ON DELETE CASCADE por defecto, así que se hace desde el ORM.
    alumnos: Mapped[list["Alumno"]] = relationship(
        back_populates="grupo", cascade="all, delete-orphan"
    )
    actividades: Mapped[list["Actividad"]] = relationship(
        back_populates="grupo", cascade="all, delete-orphan"
    )
    evaluaciones: Mapped[list["Evaluacion"]] = relationship(
        back_populates="grupo", cascade="all, delete-orphan"
    )
    sesiones: Mapped[list["SesionClase"]] = relationship(
        back_populates="grupo", cascade="all, delete-orphan"
    )


class Alumno(Base):
    __tablename__ = "alumnos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(80))
    apellidos: Mapped[str] = mapped_column(String(80))
    matricula: Mapped[str] = mapped_column(String(30), default="")
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)

    grupo: Mapped[Group] = relationship(back_populates="alumnos")
    calificaciones: Mapped[list["Calificacion"]] = relationship(
        back_populates="alumno", cascade="all, delete-orphan"
    )
    asistencias: Mapped[list["RegistroAsistencia"]] = relationship(
        back_populates="alumno", cascade="all, delete-orphan"
    )


class Actividad(Base):
    __tablename__ = "actividades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str] = mapped_column(String(20), default="tarea")  # tarea | proyecto | participacion | otra
    fecha_limite: Mapped[date | None] = mapped_column(Date, nullable=True)
    puntuacion_maxima: Mapped[float] = mapped_column(Float, default=10.0)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)

    grupo: Mapped[Group] = relationship(back_populates="actividades")
    calificaciones: Mapped[list["Calificacion"]] = relationship(
        back_populates="actividad", cascade="all, delete-orphan"
    )


class Evaluacion(Base):
    __tablename__ = "evaluaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(120))
    fecha: Mapped[date | None] = mapped_column(Date, nullable=True)
    puntuacion_maxima: Mapped[float] = mapped_column(Float, default=10.0)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)

    grupo: Mapped[Group] = relationship(back_populates="evaluaciones")
    calificaciones: Mapped[list["Calificacion"]] = relationship(
        back_populates="evaluacion", cascade="all, delete-orphan"
    )


class Calificacion(Base):
    """Calificación capturada por el docente. Pertenece a una actividad o a una evaluación, nunca a ambas."""

    __tablename__ = "calificaciones"
    __table_args__ = (
        UniqueConstraint("alumno_id", "actividad_id", name="uq_alumno_actividad"),
        UniqueConstraint("alumno_id", "evaluacion_id", name="uq_alumno_evaluacion"),
        CheckConstraint(
            "(actividad_id IS NULL) != (evaluacion_id IS NULL)", name="ck_un_solo_evento"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    alumno_id: Mapped[int] = mapped_column(ForeignKey("alumnos.id"), index=True)
    actividad_id: Mapped[int | None] = mapped_column(ForeignKey("actividades.id"), index=True, nullable=True)
    evaluacion_id: Mapped[int | None] = mapped_column(ForeignKey("evaluaciones.id"), index=True, nullable=True)
    valor: Mapped[float] = mapped_column(Float)
    observacion: Mapped[str] = mapped_column(Text, default="")
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora, onupdate=_ahora)

    alumno: Mapped["Alumno"] = relationship(back_populates="calificaciones")
    actividad: Mapped["Actividad | None"] = relationship(back_populates="calificaciones")
    evaluacion: Mapped["Evaluacion | None"] = relationship(back_populates="calificaciones")


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    accion: Mapped[str] = mapped_column(String(60))
    detalle: Mapped[str] = mapped_column(Text, default="")
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    rol: Mapped[str] = mapped_column(String(20))  # usuario | asistente
    contenido: Mapped[str] = mapped_column(Text)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)


class Planeacion(Base):
    """Planeación didáctica de un grupo. Solo su dueño la lee y la modifica.

    La institución se copia del grupo al crear la planeación, para que el registro
    conserve la escuela a la que pertenece aunque el grupo cambie después.
    """

    __tablename__ = "planeaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), index=True)
    institucion_id: Mapped[int] = mapped_column(ForeignKey("instituciones.id"), index=True)
    asignatura: Mapped[str] = mapped_column(String(80))
    titulo: Mapped[str] = mapped_column(String(160))
    temas: Mapped[list] = mapped_column(JSON, default=list)
    fecha_inicio: Mapped[date | None] = mapped_column(Date, nullable=True)
    fecha_fin: Mapped[date | None] = mapped_column(Date, nullable=True)
    duracion_sesiones: Mapped[int | None] = mapped_column(Integer, nullable=True)
    proposito: Mapped[str] = mapped_column(Text, default="")
    objetivos: Mapped[str] = mapped_column(Text, default="")
    aprendizajes_esperados: Mapped[list] = mapped_column(JSON, default=list)
    contenidos: Mapped[list] = mapped_column(JSON, default=list)
    # {"inicio": [...], "desarrollo": [...], "cierre": [...]}
    actividades: Mapped[dict] = mapped_column(JSON, default=dict)
    recursos: Mapped[list] = mapped_column(JSON, default=list)
    estrategias: Mapped[str] = mapped_column(Text, default="")
    criterios_evaluacion: Mapped[str] = mapped_column(Text, default="")
    instrumentos: Mapped[list] = mapped_column(JSON, default=list)
    observaciones: Mapped[str] = mapped_column(Text, default="")
    adecuaciones: Mapped[str] = mapped_column(Text, default="")
    estado: Mapped[str] = mapped_column(String(12), default="borrador")  # borrador | terminada
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora, onupdate=_ahora)

    grupo: Mapped["Group"] = relationship()


class Formato(Base):
    """Formato propio subido por un docente (DOCX o XLSX). Solo su dueño lo ve y lo usa.

    `campos` guarda las ubicaciones detectadas y el campo de la planeación asignado a cada una.
    El archivo original se guarda aparte y nunca se modifica.
    """

    __tablename__ = "formatos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str] = mapped_column(String(8))  # docx | xlsx
    archivo: Mapped[str] = mapped_column(String(80))  # nombre interno dentro de DATA_DIR/formatos
    campos: Mapped[list] = mapped_column(JSON, default=list)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora, onupdate=_ahora)


class DocumentoPlaneacion(Base):
    """Texto del documento editado por el docente. Tiene prioridad sobre el texto generado.

    `orden` lista todas las secciones en el orden del documento. `textos` guarda el título,
    los párrafos, los elementos y los pendientes de cada sección de texto. Las tablas de datos
    generales y de actividades siempre salen de los campos de la planeación.
    """

    __tablename__ = "documentos_planeacion"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    planeacion_id: Mapped[int] = mapped_column(ForeignKey("planeaciones.id"), unique=True, index=True)
    orden: Mapped[list] = mapped_column(JSON, default=list)
    textos: Mapped[dict] = mapped_column(JSON, default=dict)
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora, onupdate=_ahora)


class ClaseMaterial(Base):
    """Material de clase subido por el docente (PDF, Word o TXT), por grupo y asignatura.

    Solo su dueño lo ve. Se guarda el archivo original y el texto extraído. La IA lee el texto
    solo para proponer temas y contenidos; nunca guarda ni modifica nada por sí misma.
    """

    __tablename__ = "materiales_clase"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    institucion_id: Mapped[int] = mapped_column(ForeignKey("instituciones.id"))
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), index=True)
    asignatura: Mapped[str] = mapped_column(String(80))
    nombre: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str] = mapped_column(String(8))  # pdf | docx | txt
    archivo: Mapped[str] = mapped_column(String(80))  # nombre interno dentro de DATA_DIR/materiales
    texto: Mapped[str] = mapped_column(Text)
    caracteres: Mapped[int] = mapped_column(Integer)
    truncado: Mapped[bool] = mapped_column(Boolean, default=False)
    tamano: Mapped[int] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)


class AnexoPlaneacion(Base):
    """Material de clase adjuntado como anexo a una planeación. Solo lo ve el dueño de la planeación.

    El anexo se muestra al final del documento con el inicio de su texto. El material original
    se mantiene en Materiales de clase; al eliminarlo, su anexo también se quita.
    """

    __tablename__ = "anexos_planeacion"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    planeacion_id: Mapped[int] = mapped_column(ForeignKey("planeaciones.id"), index=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materiales_clase.id"), index=True)
    orden: Mapped[int] = mapped_column(Integer, default=0)



ESTADOS_ASISTENCIA = ("asistencia", "falta", "retardo", "justificante")


class SesionClase(Base):
    """Una clase de un grupo en una fecha. Cada grupo tiene como máximo una sesión por día."""

    __tablename__ = "sesiones_clase"
    __table_args__ = (UniqueConstraint("group_id", "fecha", name="uq_sesion_grupo_fecha"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), index=True)
    fecha: Mapped[date] = mapped_column(Date)
    # Clase suspendida: día perdido. No cuenta en asistencia y reacomoda la dosificación.
    suspendida: Mapped[bool] = mapped_column(Boolean, default=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)

    grupo: Mapped[Group] = relationship(back_populates="sesiones")
    registros: Mapped[list["RegistroAsistencia"]] = relationship(
        back_populates="sesion", cascade="all, delete-orphan"
    )


class RegistroAsistencia(Base):
    """Estado de asistencia de un alumno en una sesión. Sin registro, se asume 'asistencia'."""

    __tablename__ = "asistencias"
    __table_args__ = (
        UniqueConstraint("sesion_id", "alumno_id", name="uq_asistencia_sesion_alumno"),
        CheckConstraint(
            "estado IN ('asistencia', 'falta', 'retardo', 'justificante')",
            name="ck_asistencia_estado",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sesion_id: Mapped[int] = mapped_column(ForeignKey("sesiones_clase.id"), index=True)
    alumno_id: Mapped[int] = mapped_column(ForeignKey("alumnos.id"), index=True)
    estado: Mapped[str] = mapped_column(String(20))
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora, onupdate=_ahora)

    sesion: Mapped[SesionClase] = relationship(back_populates="registros")
    alumno: Mapped["Alumno"] = relationship(back_populates="asistencias")
