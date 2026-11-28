# Instalador de escritorio para Windows

El instalador incluye la interfaz y el backend empaquetado (`copiloto-backend.exe`). La persona que lo
instala no necesita Python ni Node.

## Cómo generarlo (en su PC)

1. Desde la carpeta del proyecto, empaquete el backend:
   `powershell -ExecutionPolicy Bypass -File .\backend\empaquetar_backend.ps1`
2. Genere el instalador:
   `npm run dist:win`
3. El instalador queda en `release\Copiloto Pedagógico Setup 0.1.0.exe`.

## Dónde se guardan los datos

En `%APPDATA%\copiloto-pedagogico\datos\copiloto.db`. Desinstalar o actualizar la app no borra esa carpeta.

## Pendiente de verificar

- La compilación para Windows se probó en Linux (empaquetado y arranque del backend). Falta probar el `.exe` en Windows.
- El instalador no está firmado, así que Windows mostrará una advertencia de "aplicación no reconocida". Se
  continúa con "Más información" y luego "Ejecutar de todas formas".
- La versión de escritorio no tiene acceso desde otros equipos ni desde el celular.
