const { contextBridge } = require("electron");

// La dirección del servidor llega desde el proceso principal como argumento.
// La interfaz no tiene acceso al sistema de archivos ni a la red fuera de esa dirección.
const argumento = process.argv.find((a) => a.startsWith("--copiloto-servidor="));
const apiBase = argumento ? argumento.slice("--copiloto-servidor=".length) : "http://127.0.0.1:8765";

contextBridge.exposeInMainWorld("copiloto", { apiBase });
