// Plantilla predeterminada de las planeaciones. La elige el docente en la Galería de plantillas.
export const CLAVE_PLANTILLA = "copiloto_plantilla";
export const PLANTILLA_INICIAL = "institucional";

const PLANTILLAS_VALIDAS = ["institucional", "minimalista", "academico", "moderno", "creativo", "clasico"];

export function plantillaGuardada() {
  try {
    const guardada = localStorage.getItem(CLAVE_PLANTILLA);
    return PLANTILLAS_VALIDAS.includes(guardada) ? guardada : PLANTILLA_INICIAL;
  } catch {
    return PLANTILLA_INICIAL;
  }
}

export function guardarPlantilla(clave) {
  try {
    localStorage.setItem(CLAVE_PLANTILLA, clave);
  } catch {
    // Sin almacenamiento disponible, la elección dura mientras la app esté abierta.
  }
}
