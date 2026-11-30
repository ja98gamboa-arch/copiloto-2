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
  nombre: "nombre",
  nivel: "nivel",
  institucion_id: "institución",
  horario: "horario",
  recursos: "recursos",
  group_id: "grupo",
  asignatura: "asignatura",
  titulo: "título",
  temas: "temas",
  fecha_inicio: "fecha de inicio",
  fecha_fin: "fecha de fin",
  duracion_sesiones: "duración en sesiones",
  proposito: "propósito",
  objetivos: "objetivos",
  aprendizajes_esperados: "aprendizajes esperados",
  contenidos: "contenidos",
  estrategias: "estrategias",
  criterios_evaluacion: "criterios de evaluación",
  instrumentos: "instrumentos",
  observaciones: "observaciones",
  adecuaciones: "adecuaciones",
  estado: "estado",
};

// Nombre legible del campo que falló. Si no está en la tabla, usa la clave sin guiones bajos.
function campoDelError(error) {
  const partes = (error.loc || []).filter((p) => typeof p === "string" && p !== "body" && p !== "query");
  const clave = partes[partes.length - 1];
  if (!clave) return "un dato";
  return NOMBRES_CAMPO[clave] || clave.replace(/_/g, " ");
}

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
    const campo = campoDelError(error);
    if (error.type === "missing" || (error.type === "string_too_short" && error.ctx?.min_length === 1)) {
      return `Falta llenar el campo ${campo}.`;
    }
    if (error.type === "string_too_short") {
      return `El campo ${campo} debe tener al menos ${error.ctx?.min_length} caracteres.`;
    }
    if (error.type === "string_too_long") {
      return `El campo ${campo} es demasiado largo.`;
    }
    if (error.type === "string_pattern_mismatch") {
      return `El campo ${campo} solo puede tener letras sin acentos, números, punto, guion o guion bajo.`;
    }
    if (error.type === "literal_error") {
      return `Seleccione una opción válida en el campo ${campo}.`;
    }
    if (error.type === "greater_than" || error.type === "int_parsing") {
      return `Seleccione o llene el campo ${campo}.`;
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
