# Copiloto Pedagógico

Aplicación de escritorio (Electron + React) con un backend local (FastAPI + SQLite) y un asistente de IA. Cada computadora guarda sus propios datos. La IA es opcional: sin llave API la aplicación funciona y el asistente muestra un aviso claro.

## Estructura

```
copiloto-app/
├── electron/          Ventana de escritorio y arranque del backend
├── src/               Interfaz React (menú lateral, tarjetas, módulos)
├── backend/           API local: usuarios, grupos, IA, reglas RN-01 a RN-05
│   ├── app/
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example   Plantilla de configuración (se copia a .env)
├── package.json
└── README.md
```

## Requisitos previos

- Node.js 20 o superior (con npm).
- Python 3.11 o 3.13 (en Windows, con la opción "Add python.exe to PATH" marcada al instalar). Las versiones 3.14 y 3.15 no son compatibles con las dependencias actuales.
- Git no es obligatorio.

Verifique las versiones en una terminal:

```
node -v
npm -v
python --version
```

## Paso 1. Instalar el backend (Windows, PowerShell)

Abra PowerShell dentro de la carpeta `copiloto-app`.

```
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Si PowerShell bloquea la activación con un error de "execution policy", ejecute una sola vez:

```
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Después instale las dependencias:

```
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Revise que las pruebas pasen:

```
python -m pytest -q
```

Debe aparecer `42 passed`.

Regrese a la carpeta raíz:

```
cd ..
```

**macOS / Linux:** los mismos comandos cambian solo en la activación: `source .venv/bin/activate`.

## Paso 2. Configurar el archivo .env

Desde la carpeta `backend`, copie la plantilla:

```
copy .env.example .env        (Windows)
cp .env.example .env          (macOS / Linux)
```

Abra `backend\.env` en VS Code y:

1. Escriba una clave para firmar sesiones. Genérela con el mismo entorno virtual:

   ```
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

   Copie el resultado en `JWT_SECRET=`.

2. Deje `AI_PROVIDER=none` mientras no tenga la llave API. El asistente funcionará en modo "IA no configurada".

**Nunca suba el archivo `.env` a un repositorio ni lo comparta.** Ya está incluido en `.gitignore`.

## Paso 3. Instalar la aplicación de escritorio

Desde la carpeta `copiloto-app` (no desde `backend`):

```
npm install
```

Esto descarga React, Vite, Tailwind y Electron. La primera vez Electron descarga su binario, lo que puede tardar unos minutos.

## Paso 4. Ejecutar en modo desarrollo

```
npm run dev
```

Se abren dos procesos: Vite (interfaz en el puerto 5173) y la ventana de Electron. Electron inicia el backend automáticamente con el Python de `backend\.venv`. Los cambios en la interfaz se ven al guardar el archivo.

Para ejecutar el backend a mano (útil para depurar), use dos terminales:

```
# Terminal 1, dentro de backend con el entorno activado
python -m uvicorn app.main:app --host 127.0.0.1 --port 8765

# Terminal 2, en copiloto-app
set BACKEND_MANUAL=1          (Windows PowerShell: $env:BACKEND_MANUAL="1")
npm run dev
```

## Paso 5. Crear el primer administrador

La primera vez que abre la aplicación aparece la pantalla "Crear administrador". Escriba un usuario (3 a 50 caracteres: letras, números, punto, guion o guion bajo) y una contraseña de al menos 8 caracteres. Esa cuenta puede crear las demás.

## Paso 6. Agregar usuarios del equipo

Cada persona tiene su cuenta en su propia computadora.

1. Entre con la cuenta de administrador.
2. Vaya a **Configuración** y llene "Crear cuenta de usuario".
3. Elija el rol: **Docente** o **Administrador**.
4. Comparta la contraseña inicial en persona. Cada persona puede cambiarla después (pida al administrador que la restablezca creando una cuenta nueva si todavía no hay función de cambio de contraseña).

## Paso 7. Registrar grupos

En **Grupos**, pulse **Nuevo**, llene nombre, nivel, horario, número de alumnos y recursos, y pulse **Guardar**. Para editar, seleccione el grupo en la lista. Para eliminar, use el botón **Eliminar** (pide confirmación).

## Paso 7b. Registrar alumnos

Entre al grupo y abra la pestaña **Alumnos**.

- **Alta manual:** botón **Nuevo alumno**. Nombre y apellidos son obligatorios; la matrícula es opcional.
- **Editar, dar de baja, reactivar o eliminar:** use los íconos de cada fila. Dar de baja conserva el historial del alumno; eliminar borra el registro.
- **Importar una lista:** descargue la plantilla (.xlsx o .csv), llénela y use **Importar lista**. El asistente le muestra las columnas, revisa cada fila y marca los errores y los alumnos repetidos antes de guardar. Puede elegir si los repetidos se omiten o se actualizan.
- Límites de importación: 500 filas y 5 MB por archivo.

El número de alumnos del grupo se calcula solo, a partir de los alumnos activos.

## Paso 7c. Actividades, evaluaciones y calificaciones

- **Actividades y evaluaciones:** en el grupo, abra la pestaña correspondiente y use **Nueva**. Cada una tiene nombre, fecha (opcional) y puntuación máxima. Las actividades además tienen tipo: tarea, proyecto, participación u otra.
- **Calificaciones:** abra la pestaña **Calificaciones**. Escriba la calificación en la casilla del alumno y salga de ella (o presione Enter) para guardarla. Deje la casilla vacía para quitarla. No se puede capturar un valor mayor que la puntuación máxima del evento.
- **Promedio:** cada alumno muestra su promedio sobre 10, calculado con todas sus calificaciones.
- **Historial académico:** elija un alumno para ver sus calificaciones, sus promedios de actividades y de evaluaciones, y sus observaciones.
- Las calificaciones las captura únicamente el docente. La IA no asigna ni modifica calificaciones.
- Eliminar una actividad o evaluación también borra las calificaciones capturadas en ella. Un alumno con calificaciones no se puede eliminar; dé de baja al alumno para conservar su historial.

## Paso 8. Activar la IA (cuando tenga la llave API)

1. Obtenga una llave en la consola de Anthropic.
2. Abra `backend\.env` y configure:

   ```
   AI_PROVIDER=anthropic
   ANTHROPIC_API_KEY=su-llave-aqui
   AI_MODEL=claude-sonnet-5-5
   ```

3. Cierre la aplicación y vuelva a ejecutar `npm run dev`.
4. En **Configuración** debe aparecer "Configurada". En **Asistente IA** escriba una consulta de prueba.

La llave solo vive en `backend\.env`. La interfaz nunca la muestra ni la guarda.

## Paso 9. Generar el instalable (opcional)

```
npm run build
npm start
```

`npm run build` crea la carpeta `dist` con la interfaz. `npm start` abre la aplicación sin Vite.

## Paso 10. Versión web (opcional)

El mismo proyecto puede usarse desde Chrome, Edge o Firefox en modo servidor, con datos centralizados y HTTPS. Para probarlo en su computadora y para desplegarlo en un servidor, siga `DESPLIEGUE.md`.

La app de escritorio sigue usando `MODO=escritorio` y datos propios de cada computadora.

## Solución de problemas

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| "No se pudo conectar con el servicio local" | El backend no arrancó | Revise la terminal de `npm run dev`. Verifique que exista `backend\.venv`. |
| `Activate.ps1 cannot be loaded` | Política de ejecución de PowerShell | Ejecute `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `Table 'users' is already defined` al correr pytest | Versión de Python no compatible | Use Python 3.11 o 3.13 con `py -3.11 -m venv .venv` |
| `Electron failed to install correctly` | La descarga de Electron no terminó | Borre `node_modules\electron\dist` y repita `npm install`. Si el proyecto está en OneDrive, muévalo a una carpeta fuera de OneDrive, como `C:\Proyectos` |
| Puerto 8765 ocupado | Otro backend sigue activo | Cierre la otra ventana o termine el proceso `python` en el administrador de tareas |
| Puerto 5173 ocupado | Otro Vite sigue activo | Cierre la otra terminal con `npm run dev` |
| "IA no configurada" | `AI_PROVIDER` sigue en `none` | Complete el paso 8 y reinicie |
| "Sesión expirada" o pide entrar de nuevo | El token venció (480 minutos) | Vuelva a iniciar sesión |
| `npm install` falla al descargar Electron | Red o proxy | Repita el comando; si sigue fallando, consulte con el administrador de red |

## Notas de seguridad

- Las contraseñas se guardan con Argon2; nunca en texto plano.
- Cada usuario solo ve sus propios grupos y su propio historial del asistente.
- Los registros de auditoría guardan eventos (inicio de sesión, consultas a la IA), pero no el texto de las conversaciones.
- Si no define `JWT_SECRET`, el backend genera una clave temporal y las sesiones se pierden al reiniciar. Defina la clave en el paso 2.
- Los datos viven en `backend\data\copiloto.db` de cada computadora. No se comparten entre equipos.
