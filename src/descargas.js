import { BASE } from "./config.js";
import { getToken } from "./api.js";

// Pide un archivo al servicio y lo descarga con el nombre que indica el servidor.
export async function descargar(ruta, { method = "GET", body, nombrePorDefecto = "archivo" } = {}) {
  const cabeceras = {};
  const token = getToken();
  if (token) cabeceras.Authorization = `Bearer ${token}`;
  const init = { method, headers: cabeceras };
  if (body !== undefined) {
    cabeceras["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  let r;
  try {
    r = await fetch(BASE + ruta, init);
  } catch {
    throw new Error("No hay conexión con el servicio local.");
  }
  if (!r.ok) {
    const datos = await r.json().catch(() => null);
    throw new Error(typeof datos?.detail === "string" ? datos.detail : `Error del servicio (${r.status})`);
  }
  const nombre = /filename="([^"]+)"/.exec(r.headers.get("content-disposition") || "")?.[1] || nombrePorDefecto;
  const url = URL.createObjectURL(await r.blob());
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = nombre;
  enlace.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
