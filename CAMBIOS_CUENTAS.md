# Cuentas personales: cambios y migración

## Qué cambia

- **Registro público** desde la pantalla de acceso. No requiere aprobación ni institución.
  La primera cuenta de un servidor nuevo es la administradora técnica.
- **Espacio personal**: cada cuenta tiene un espacio de trabajo individual. Grupos, alumnos,
  planeaciones, formatos, materiales, actividades y calificaciones pertenecen a esa cuenta.
- **Instituciones opcionales**: cualquier usuario puede registrar una institución y queda como
  director. Otras personas se unen con un código de invitación (vence y tiene límite de usos).
- **Aislamiento**: cada recurso privado se consulta filtrando por el dueño en el backend. Las
  pruebas comprueban que otra cuenta, el director de la misma institución y el administrador
  reciben 404 o 403 al intentar leer, modificar o borrar esos recursos.
- **Administrador técnico**: administra instituciones, integrantes y cuentas. No recibe correos,
  nombres ni contenido de las cuentas. La lista de usuarios solo muestra nombre de usuario y rol.
- **Auditoría sin contenido**: el registro de operaciones guarda identificadores, no títulos de
  planeaciones, nombres de grupos, formatos o materiales.
- **Configuración** dividida en: perfil personal, instituciones, seguridad (correo y contraseña),
  preferencias (plantilla predeterminada e inteligencia artificial) y, para el administrador,
  administración técnica.
- **Correo opcional**: verificación y recuperación de contraseña por código de un solo uso, que
  vence (60 min para verificar, 30 min para recuperar). Requiere configurar SMTP en el .env.

## Migración

La base de datos existente se conserva. Al iniciar el backend:

1. Se revisa si faltan columnas nuevas en `users` e `instituciones`.
2. Si faltan, se copia el archivo completo a `data/respaldos/copiloto-antes-de-cuentas-AAAAMMDD-HHMMSS.db`.
3. Se agregan las columnas con `ALTER TABLE` (no se borra nada).
4. Las tablas nuevas (`tokens_cuenta`, `invitaciones`) se crean automáticamente.
5. Cada cuenta existente obtiene su espacio personal en el primer inicio de sesión.

Las cuentas, grupos, planeaciones y demás datos anteriores siguen igual. Si algo falla, copie el
respaldo sobre `data/copiloto.db` con el backend detenido.

## IA del servidor (exclusiva de la persona desarrolladora)

- La configuración de IA es única para toda la aplicación. Solo el rol `desarrollador` la ve y la cambia, en Configuración → Inteligencia artificial. Todas las cuentas usan ese proveedor y modelo.
- Proveedores: Anthropic, Google Gemini, o cualquier servicio compatible con la API de OpenAI (OpenAI, Groq, Mistral, DeepSeek, OpenRouter, Ollama, LM Studio).
- Tabla `configuracion_ia` (una sola fila). La llave se guarda cifrada (`cifrado.py`, Fernet). La clave maestra sale de `CLAVE_CIFRADO` o de `data/clave_cifrado.key`; respáldela junto con la base de datos.
- Rutas técnicas (`/ia/configuracion`, `/ia/activo`, `/ia/detectar`, `/ia/modelos`, `/ia/probar`, `/ia/llave`): exigen el rol `desarrollador` en el backend. Administrador y docente reciben 403.
- `/ia/estado` solo indica si el servicio está disponible (`{"configurada": bool}`). Ninguna respuesta devuelve la llave completa; la vista muestra inicio y final enmascarados.
- Sin configuración activa, el Asistente y la planeación muestran: «El servicio de IA no está disponible temporalmente.»
- Desactivar el servicio corta la IA para todas las cuentas sin borrar la configuración.
- Los campos `llave_ia`, `ia_proveedor`, `ia_modelo`, `ia_base_url` de versiones anteriores se vacían al iniciar. Antes se respalda la base de datos en `data/respaldos/`. Las llaves personales quedan solo en esa copia.
- El `.env` ya no define la IA (`AI_PROVIDER`, `ANTHROPIC_API_KEY` se ignoran).
- Asignar el rol (solo desde el servidor, nunca desde la app):
  `python scripts/asignar_rol.py <usuario> desarrollador`. Para retirarlo, use `docente` o `admin`.
- El registro público y `POST /auth/usuarios` no aceptan el rol `desarrollador`.
- Direcciones de servicios: solo https, o http en localhost. Se bloquean direcciones de metadatos de la nube (169.254.x.x).
- Pruebas de permisos: `tests/test_ia_permisos.py` (docente, administrador, desarrollador y sin sesión, contra cada ruta técnica; fuga de la llave; auditoría; migración).
- El rol se lee de la base de datos en cada petición, así que un cambio de rol surte efecto de inmediato, aunque el token de sesión siga vigente.

## Limitaciones conocidas

- Las sesiones (JWT) duran hasta 8 horas. Al cambiar la contraseña, las sesiones abiertas en otros
  equipos siguen válidas hasta que venzan.
- Los contadores de intentos viven en memoria: se reinician al reiniciar el backend.
- Asistencia, calendario y reportes no existen en el código actual; cuando se construyan, deben
  usar el mismo filtro por dueño.
