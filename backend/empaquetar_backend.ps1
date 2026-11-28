# Convierte el backend en un ejecutable (copiloto-backend.exe) para el instalador de Windows.
# Se ejecuta desde la carpeta backend con el entorno virtual ya creado.
Set-Location $PSScriptRoot
.\.venv\Scripts\python.exe -m pip install -q pyinstaller
.\.venv\Scripts\pyinstaller.exe --noconfirm --onedir --name copiloto-backend `
  --distpath build-desktop --workpath build-tmp --specpath build-tmp --paths . `
  --collect-all reportlab --collect-all pypdfium2 --collect-all argon2 `
  --collect-all anthropic --collect-all httpx --collect-all cryptography `
  --collect-submodules uvicorn --collect-submodules app `
  --hidden-import uvicorn.logging --hidden-import uvicorn.loops.auto `
  --hidden-import uvicorn.protocols.http.auto --hidden-import uvicorn.protocols.websockets.auto `
  --hidden-import uvicorn.lifespan.on `
  desktop_entry.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller falló. Revise los mensajes de arriba." }
Write-Host "Backend empaquetado en backend\build-desktop\copiloto-backend"
