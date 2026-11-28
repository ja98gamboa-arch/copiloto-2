import { BASE } from "./config.js";

const CLAVE_TOKEN = "copiloto_token";

const NOMBRES_CAMPO = {
  username: "usuario",
  password: "contraseña",
  password_confirmacion: "confirmación de la contraseña",
  confirmacion: "confirmación de la contraseña",
  clave_nueva: "contraseña nueva",
  clave_actual: "contraseña actual",
  correo: "correo",
  nombre_completo: "nombre completo",
  codigo: "código",
};

export function getToken() {
  return localStorage.getItem(CLAVE_TOKEN);
}

export function setToken(token) {
  if (token) localStorage.setItem(CLAVE_TOKEN, token);
  else localStorage.removeItem(CLAVE_TOKEN);
}

function mensajeDeError(data, status) {
  const detalle = data?.detail;
  if (typeof detalle === "string") return detalle;
  if (Array.isArray(detalle) && detalle.length) {
    const error = detalle[0];
    const campo = NOMBRES_CAMPO[error.loc?.[error.loc.length - 1]] || "un dato";
    if (error.type === "string_too_short") {
      return `La ${campo} debe tener al menos ${error.ctx?.min_length} caracteres.`;
    }
    if (error.type === "string_too_long") {
      return `La ${campo} es demasiado larga.`;
    }
    if (error.type === "string_pattern_mismatch") {
      return `La ${campo} solo puede tener letras sin acentos, números, punto, guion o guion bajo.`;
    }
    return `Revise el campo ${campo}.`;
  }
  return `Error del servicio (${status})`;
}

export async function api(ruta, { method = "GET", body } = {}) {
  const cabeceras = { "Content-Type": "application/json" };
  const token = getToken();
  if (token) cabeceras.Authorization = `Bearer ${token}`;

  let respuesta;
  try {
    respuesta = await fetch(BASE + ruta, {
      method,
      headers: cabeceras,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("No hay conexión con el servicio local.");
  }

  const contenido = respuesta.headers.get("content-type") || "";
  const data = contenido.includes("application/json") ? await respuesta.json() : null;
  if (!respuesta.ok) throw new Error(mensajeDeError(data, respuesta.status));
  return data;
}
