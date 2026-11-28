import { useEffect, useState } from "react";
import { Check } from "lucide-react";
import { api } from "../api.js";
import PlantillaPreview from "../components/PlantillaPreview.jsx";
import { guardarPlantilla, plantillaGuardada } from "../plantillas.js";

export default function Galeria() {
  const [plantillas, setPlantillas] = useState([]);
  const [seleccionada, setSeleccionada] = useState(plantillaGuardada());
  const [error, setError] = useState("");
  const [aviso, setAviso] = useState("");

  useEffect(() => {
    api("/planeaciones/plantillas")
      .then(setPlantillas)
      .catch((err) => setError(err.message));
  }, []);

  function elegir(clave) {
    guardarPlantilla(clave);
    setSeleccionada(clave);
    const nombre = plantillas.find((p) => p.clave === clave)?.nombre;
    setAviso(`Plantilla ${nombre} elegida. Se usará al descargar sus planeaciones.`);
  }

  return (
    <section className="max-w-6xl">
      <header className="mb-6">
        <h1 className="text-2xl font-semibold">Galería de plantillas</h1>
        <p className="text-slate-600">
          Elija cómo se verán sus planeaciones al descargarlas en Word o PDF. La plantilla cambia la presentación, no el contenido.
          Puede cambiarla en cada planeación desde el editor.
        </p>
      </header>

      {error && <p className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {aviso && <p className="mb-4 rounded-lg bg-green-50 px-3 py-2 text-sm text-green-800">{aviso}</p>}

      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
        {plantillas.map((p) => {
          const activa = seleccionada === p.clave;
          return (
            <article
              key={p.clave}
              className={`flex flex-col overflow-hidden rounded-xl border-2 bg-white ${activa ? "border-blue-600" : "border-slate-200"}`}
            >
              <div className="border-b border-slate-200 bg-slate-100 p-4">
                <PlantillaPreview plantilla={p} compacta />
              </div>
              <div className="flex flex-1 flex-col gap-2 p-4">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="font-semibold text-slate-900">{p.nombre}</h2>
                  {activa && (
                    <span className="flex items-center gap-1 text-xs font-medium text-blue-700">
                      <Check size={14} /> Seleccionada
                    </span>
                  )}
                </div>
                <p className="text-sm text-slate-600">{p.descripcion}</p>
                <div className="mt-auto flex items-center gap-2 pt-2">
                  <span className="h-4 w-4 rounded" style={{ background: `#${p.color.principal}` }} title="Color principal" />
                  <span className="h-4 w-4 rounded" style={{ background: `#${p.color.acento}` }} title="Color de acento" />
                  <span className="ml-auto text-xs text-slate-500">{p.fuente_docx}</span>
                </div>
                <button
                  type="button"
                  onClick={() => elegir(p.clave)}
                  aria-pressed={activa}
                  className={`mt-2 rounded-lg px-3 py-2 text-sm font-medium ${
                    activa ? "bg-blue-600 text-white" : "border border-slate-300 bg-white hover:bg-slate-50"
                  }`}
                >
                  {activa ? "Plantilla seleccionada" : "Usar esta plantilla"}
                </button>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
