// Dirección del backend según dónde corre la interfaz:
// - Escritorio (Electron): el preload entrega la dirección del backend local.
// - Desarrollo con Vite: backend local en el puerto 8765.
// - Web en servidor: la interfaz y la API comparten origen, así que se usa el mismo sitio.
// VITE_API_BASE permite forzar una dirección distinta al compilar.
export function direccionBackend() {
  if (typeof window !== "undefined" && window.copiloto?.apiBase) return window.copiloto.apiBase;
  if (import.meta.env.VITE_API_BASE) return import.meta.env.VITE_API_BASE;
  if (import.meta.env.DEV) return "http://127.0.0.1:8765";
  return window.location.origin;
}

export const BASE = direccionBackend();

// En modo servidor, la interfaz existe solo en la web; Electron siempre trae preload.
export const EN_ESCRITORIO = typeof window !== "undefined" && !!window.copiloto;
