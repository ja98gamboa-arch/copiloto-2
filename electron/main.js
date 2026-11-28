const { app, BrowserWindow, dialog } = require("electron");
const path = require("path");
const fs = require("fs");
const { spawn } = require("child_process");

const MODO_DESARROLLO = !!process.env.ELECTRON_DEV;
const DIR_PROYECTO = path.join(__dirname, "..");
const DIR_BACKEND = path.join(DIR_PROYECTO, "backend");
const RUTA_CONFIG = path.join(DIR_PROYECTO, "servidor.json");
const SERVIDOR_LOCAL_PREDETERMINADO = "http://127.0.0.1:8765";
let backend = null;

// La dirección del servidor central: variable de entorno, luego servidor.json, luego la local.
function direccionServidor() {
  if (process.env.COPILOTO_SERVIDOR) return process.env.COPILOTO_SERVIDOR.trim();
  if (fs.existsSync(RUTA_CONFIG)) {
    try {
      const { servidor } = JSON.parse(fs.readFileSync(RUTA_CONFIG, "utf8"));
      if (servidor) return String(servidor).trim();
    } catch {
      return null;
    }
  }
  return SERVIDOR_LOCAL_PREDETERMINADO;
}

function es_local(direccion) {
  try {
    const { hostname } = new URL(direccion);
    return ["127.0.0.1", "localhost", "[::1]"].includes(hostname);
  } catch {
    return false;
  }
}

// Usa el Python del entorno virtual del backend si existe; si no, el del sistema.
function pythonDelProyecto() {
  const venv =
    process.platform === "win32"
      ? path.join(DIR_BACKEND, ".venv", "Scripts", "python.exe")
      : path.join(DIR_BACKEND, ".venv", "bin", "python");
  if (fs.existsSync(venv)) return venv;
  return process.platform === "win32" ? "python" : "python3";
}

// Solo para desarrollo: si el servidor configurado es esta misma computadora, Electron levanta
// un backend local en modo escritorio. En producción el servidor es central y Electron no inicia nada.
function iniciarBackendLocal(direccion) {
  if (process.env.BACKEND_MANUAL === "1" || !es_local(direccion)) return;
  const puerto = new URL(direccion).port || "8765";
  if (app.isPackaged) {
    // Instalador: el backend viene empaquetado y sus datos van a la carpeta del usuario.
    const nombre = process.platform === "win32" ? "copiloto-backend.exe" : "copiloto-backend";
    const ejecutable = path.join(process.resourcesPath, "backend", nombre);
    const carpetaUsuario = app.getPath("userData");
    const datos = path.join(carpetaUsuario, "datos");
    fs.mkdirSync(datos, { recursive: true });
    backend = spawn(ejecutable, ["--host", "127.0.0.1", "--port", puerto], {
      cwd: carpetaUsuario,
      stdio: "inherit",
      windowsHide: true,
      env: { ...process.env, MODO: "escritorio", DATA_DIR: datos },
    });
  } else {
    backend = spawn(
    pythonDelProyecto(),
    ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", puerto],
      { cwd: DIR_BACKEND, stdio: "inherit", windowsHide: true, env: { ...process.env, MODO: "escritorio" } }
    );
  }
  backend.on("exit", (codigo) => {
    backend = null;
    if (codigo) console.error(`El backend terminó con código ${codigo}. Revise la terminal.`);
  });
}

function crearVentana(direccion) {
  const ventana = new BrowserWindow({
    width: 1280,
    height: 820,
    minWidth: 980,
    minHeight: 640,
    title: "Copiloto Pedagógico",
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      additionalArguments: [`--copiloto-servidor=${direccion}`],
    },
  });
  if (MODO_DESARROLLO) {
    ventana.loadURL("http://localhost:5173");
  } else {
    ventana.loadFile(path.join(DIR_PROYECTO, "dist", "index.html"));
  }
}

app.whenReady().then(() => {
  const direccion = direccionServidor();
  if (!direccion) {
    dialog.showErrorBox(
      "Servidor no configurado",
      `No se pudo leer ${RUTA_CONFIG}. Revise que sea un JSON válido con la clave "servidor".`
    );
    app.quit();
    return;
  }
  iniciarBackendLocal(direccion);
  crearVentana(direccion);
  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) crearVentana(direccion);
  });
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});

app.on("before-quit", () => {
  if (backend) backend.kill();
});
