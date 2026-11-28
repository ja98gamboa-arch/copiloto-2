// OCR en el navegador con Tesseract.js (idioma español incluido en la app).
// Se usa antes de subir un formato escaneado. Si no funciona, el servidor
// lo intenta con su propio OCR o con la IA.
import { createWorker } from "tesseract.js";
import * as pdfjs from "pdfjs-dist";
import urlTrabajadorPdf from "pdfjs-dist/build/pdf.worker.min.mjs?url";

pdfjs.GlobalWorkerOptions.workerSrc = urlTrabajadorPdf;

export const MAX_PAGINAS = 5;
export const MAX_LINEAS = 400;
export const MAX_CARACTERES_LINEA = 300;

// El OCR suele leer los espacios para llenar como guiones sueltos o con ruido
// (por ejemplo "______---—"). Se dejan como guiones bajos para que el detector de campos los reconozca.
function limpiarLinea(linea) {
  const texto = linea.trim().slice(0, MAX_CARACTERES_LINEA);
  const partes = texto.match(/^(.*?:)\s*(.*)$/u);
  if (!partes) return texto;
  const [, etiqueta, resto] = partes;
  if (/[_.\-—–]/u.test(resto) && /^[\s_.\-—–]*$/u.test(resto)) return `${etiqueta} ______`;
  return texto;
}

function limpiarLineas(texto) {
  return texto
    .split("\n")
    .map(limpiarLinea)
    .filter(Boolean)
    .slice(0, MAX_LINEAS);
}

async function crearLector(onProgreso) {
  return createWorker("spa", 1, {
    workerPath: "./ocr/worker.min.js",
    workerBlobURL: false,
    corePath: "./ocr/",
    langPath: "./tessdata",
    logger: (mensaje) => {
      if (onProgreso && typeof mensaje.progress === "number") {
        onProgreso(mensaje.status, mensaje.progress);
      }
    },
  });
}

// Un PDF con texto seleccionable no necesita OCR: el servidor ya lo lee.
async function pdfTieneTexto(documento) {
  const pagina = await documento.getPage(1);
  const texto = await pagina.getTextContent();
  return texto.items.some((item) => item.str && item.str.trim());
}

async function paginasDePdf(archivo) {
  const documento = await pdfjs.getDocument({ data: new Uint8Array(await archivo.arrayBuffer()) }).promise;
  try {
    if (await pdfTieneTexto(documento)) return null;
    const canvases = [];
    for (let i = 1; i <= Math.min(documento.numPages, MAX_PAGINAS); i += 1) {
      const pagina = await documento.getPage(i);
      const vista = pagina.getViewport({ scale: 2 });
      const canvas = document.createElement("canvas");
      canvas.width = Math.floor(vista.width);
      canvas.height = Math.floor(vista.height);
      await pagina.render({ canvasContext: canvas.getContext("2d"), viewport: vista }).promise;
      canvases.push(canvas);
    }
    return canvases;
  } finally {
    documento.destroy();
  }
}

// Devuelve { lineas, origen: "ocr" } o null si el PDF ya tiene texto
// (en ese caso el servidor lo lee sin OCR). Lanza error si el OCR falla.
export async function leerConOcr(archivo, extension, onProgreso) {
  let fuentes;
  if (extension === "pdf") {
    fuentes = await paginasDePdf(archivo);
    if (fuentes === null) return null;
  } else {
    fuentes = [archivo];
  }

  const lector = await crearLector(onProgreso);
  try {
    await lector.setParameters({ tessedit_pageseg_mode: "6" });
    const lineas = [];
    for (const fuente of fuentes) {
      const { data } = await lector.recognize(fuente);
      lineas.push(...limpiarLineas(data.text));
    }
    if (!lineas.length) throw new Error("El OCR no encontró texto");
    return { lineas: lineas.slice(0, MAX_LINEAS), origen: "ocr" };
  } finally {
    await lector.terminate();
  }
}
