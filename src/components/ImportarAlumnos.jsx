import { useState } from "react";
import { ArrowLeft, CheckCircle2, FileSpreadsheet } from "lucide-react";
import { getToken } from "../api.js";

import { BASE } from "../config.js";
const select = "w-full rounded-lg border border-slate-300 px-3 py-2 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-200";

const CAMPOS = [
  { clave: "nombre", etiqueta: "Nombre(s)", obligatorio: true },
  { clave: "apellidos", etiqueta: "Apellidos", obligatorio: true },
  { clave: "matricula", etiqueta: "Matrícula", obligatorio: false },
];

// Envía el archivo al servidor. modo: "previa" (revisar) o "confirmar" (guardar).
async function enviar(grupoId, archivo, { modo, mapeo = null, duplicados = "omitir" }) {
  const datos = new FormData();
  datos.append("archivo", archivo);
  datos.append("modo", modo);
  datos.append("duplicados", duplicados);
  if (mapeo) datos.append("mapeo", JSON.stringify(mapeo));

  let respuesta;
  try {
    respuesta = await fetch(`${BASE}/grupos/${grupoId}/alumnos/importar`, {
      method: "POST",
      headers: { Authorization: `Bearer ${getToken()}` },
      body: datos,
    });
  } catch {
    throw new Error("No hay conexión con el servicio local.");
  }
  const data = await respuesta.json().catch(() => null);
  if (!respuesta.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "No se pudo procesar el archivo.");
  return data;
}

export default function ImportarAlumnos({ grupoId, onCancelar, onTerminado }) {
  const [paso, setPaso] = useState("archivo");
  const [archivo, setArchivo] = useState(null);
  const [columnas, setColumnas] = useState([]);
  const [mapeo, setMapeo] = useState({ nombre: "", apellidos: "", matricula: "" });
  const [revision, setRevision] = useState(null);
  const [duplicados, setDuplicados] = useState("omitir");
  const [resultado, setResultado] = useState(null);
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(false);

  async function leerColumnas(evento) {
    evento.preventDefault();
    if (!archivo) return;
    setError("");
    setCargando(true);
    try {
      const datos = await enviar(grupoId, archivo, { modo: "previa" });
      setColumnas(datos.columnas);
      setMapeo({
        nombre: datos.sugerido.nombre || "",
        apellidos: datos.sugerido.apellidos || "",
        matricula: datos.sugerido.matricula || "",
      });
      setPaso("mapeo");
    } catch (err) {
      setError(err.message);
    } finally {
      setCargando(false);
    }
  }

  async function revisar(evento) {
    evento.preventDefault();
    setError("");
    setCargando(true);
    try {
      const mapeoLimpio = Object.fromEntries(Object.entries(mapeo).map(([k, v]) => [k, v || null]));
      const datos = await enviar(grupoId, archivo, { modo: "previa", mapeo: mapeoLimpio });
      setRevision(datos);
      setPaso("revision");
    } catch (err) {
      setError(err.message);
    } finally {
      setCargando(false);
    }
  }

  async function confirmar() {
    setError("");
    setCargando(true);
    try {
      const mapeoLimpio = Object.fromEntries(Object.entries(mapeo).map(([k, v]) => [k, v || null]));
      const datos = await enviar(grupoId, archivo, { modo: "confirmar", mapeo: mapeoLimpio, duplicados });
      setResultado(datos);
      setPaso("resultado");
    } catch (err) {
      setError(err.message);
    } finally {
      setCargando(false);
    }
  }

  const cabecera = (
    <div className="mb-4 flex items-center justify-between">
      <h2 className="text-lg font-semibold">Importar lista de alumnos</h2>
      <button type="button" onClick={onCancelar} className="flex items-center gap-2 text-sm text-blue-700 hover:underline">
        <ArrowLeft size={16} /> Volver a alumnos
      </button>
    </div>
  );

  if (paso === "archivo") {
    return (
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        {cabecera}
        <p className="mb-4 text-sm text-slate-600">
          Use un archivo Excel (.xlsx) o CSV (.csv) con los nombres en la primera fila. Máximo 500 filas y 5 MB.
          Puede descargar la plantilla desde la pestaña de alumnos.
        </p>
        <form onSubmit={leerColumnas} className="space-y-4">
          <input
            type="file"
            accept=".xlsx,.csv"
            onChange={(e) => setArchivo(e.target.files?.[0] || null)}
            className="block w-full rounded-lg border border-dashed border-slate-300 p-4 text-sm"
          />
          {archivo && (
            <p className="flex items-center gap-2 text-sm text-slate-700">
              <FileSpreadsheet size={16} /> {archivo.name}
            </p>
          )}
          {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
          <div className="flex gap-3">
            <button type="submit" disabled={!archivo || cargando} className="rounded-lg bg-blue-600 px-4 py-2 text-white hover:bg-blue-700 disabled:opacity-50">
              {cargando ? "Leyendo archivo..." : "Continuar"}
            </button>
            <button type="button" onClick={onCancelar} className="rounded-lg border border-slate-300 px-4 py-2 hover:bg-slate-50">Cancelar</button>
          </div>
        </form>
      </section>
    );
  }

  if (paso === "mapeo") {
    return (
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        {cabecera}
        <p className="mb-4 text-sm text-slate-600">Indique qué columna del archivo corresponde a cada dato.</p>
        <form onSubmit={revisar} className="grid gap-4 md:grid-cols-3">
          {CAMPOS.map((campo) => (
            <label key={campo.clave} className="text-sm">
              <span className="mb-1 block font-medium">
                {campo.etiqueta} {campo.obligatorio ? "" : <span className="text-slate-500">(opcional)</span>}
              </span>
              <select
                required={campo.obligatorio}
                className={select}
                value={mapeo[campo.clave]}
                onChange={(e) => setMapeo({ ...mapeo, [campo.clave]: e.target.value })}
              >
                <option value="">{campo.obligatorio ? "Seleccione una columna" : "No usar"}</option>
                {columnas.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </label>
          ))}
          {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700 md:col-span-3">{error}</p>}
          <div className="flex gap-3 md:col-span-3">
            <button type="submit" disabled={cargando} className="rounded-lg bg-blue-600 px-4 py-2 text-white hover:bg-blue-700 disabled:opacity-50">
              {cargando ? "Revisando..." : "Revisar datos"}
            </button>
            <button type="button" onClick={() => setPaso("archivo")} className="rounded-lg border border-slate-300 px-4 py-2 hover:bg-slate-50">Cambiar archivo</button>
          </div>
        </form>
      </section>
    );
  }

  if (paso === "revision") {
    const { resumen, filas } = revision;
    const haySeleccionables = resumen.nuevas + (duplicados === "actualizar" ? resumen.duplicadas_grupo : 0) > 0;
    return (
      <section className="space-y-4">
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          {cabecera}
          <div className="grid gap-4 sm:grid-cols-4">
            <Cifra titulo="Nuevos" valor={resumen.nuevas} tono="verde" />
            <Cifra titulo="Ya existen en el grupo" valor={resumen.duplicadas_grupo} tono="ambar" />
            <Cifra titulo="Repetidos en el archivo" valor={resumen.duplicadas_archivo} tono="ambar" />
            <Cifra titulo="Con errores" valor={resumen.con_errores} tono="rojo" />
          </div>

          <div className="mt-6 flex flex-wrap items-center gap-4">
            <label className="text-sm">
              <span className="mr-2 font-medium">Si el alumno ya existe:</span>
              <select className="rounded-lg border border-slate-300 px-3 py-1.5" value={duplicados} onChange={(e) => setDuplicados(e.target.value)}>
                <option value="omitir">Omitirlo</option>
                <option value="actualizar">Actualizar sus datos</option>
              </select>
            </label>
            <button type="button" onClick={confirmar} disabled={cargando || !haySeleccionables} className="rounded-lg bg-blue-600 px-4 py-2 text-white hover:bg-blue-700 disabled:opacity-50">
              {cargando ? "Guardando..." : "Confirmar importación"}
            </button>
            <button type="button" onClick={() => setPaso("mapeo")} className="rounded-lg border border-slate-300 px-4 py-2 hover:bg-slate-50">Cambiar columnas</button>
          </div>
          {error && <p className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
          {!haySeleccionables && <p className="mt-4 text-sm text-slate-600">No hay alumnos nuevos para guardar. Corrija el archivo o cambie la opción de duplicados.</p>}
        </div>

        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="px-4 py-3 font-medium">Fila</th>
                <th className="px-4 py-3 font-medium">Nombre(s)</th>
                <th className="px-4 py-3 font-medium">Apellidos</th>
                <th className="px-4 py-3 font-medium">Matrícula</th>
                <th className="px-4 py-3 font-medium">Resultado</th>
              </tr>
            </thead>
            <tbody>
              {filas.map((f) => (
                <tr key={f.fila} className="border-t border-slate-100">
                  <td className="px-4 py-2 text-slate-500">{f.fila}</td>
                  <td className="px-4 py-2">{f.datos.nombre || "—"}</td>
                  <td className="px-4 py-2">{f.datos.apellidos || "—"}</td>
                  <td className="px-4 py-2">{f.datos.matricula || "—"}</td>
                  <td className="px-4 py-2">
                    {f.errores.length > 0 ? (
                      <span className="text-red-700">{f.errores.join(" ")}</span>
                    ) : f.duplicado === "grupo" ? (
                      <span className="text-amber-700">Ya existe en el grupo</span>
                    ) : f.duplicado === "archivo" ? (
                      <span className="text-amber-700">Repetido en el archivo</span>
                    ) : (
                      <span className="text-green-700">Nuevo</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {filas.length === 0 && <p className="p-6 text-center text-sm text-slate-600">El archivo no tiene filas con datos.</p>}
        </div>
      </section>
    );
  }

  // paso "resultado"
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      {cabecera}
      <div className="flex items-start gap-3">
        <CheckCircle2 className="mt-0.5 text-green-600" size={22} />
        <div className="text-sm">
          <p className="font-medium">Importación terminada.</p>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-slate-700">
            <li>Alumnos nuevos guardados: {resultado.creados}</li>
            <li>Alumnos actualizados: {resultado.actualizados}</li>
            <li>Filas omitidas (duplicadas): {resultado.omitidos}</li>
            <li>Filas con errores (no se guardaron): {resultado.con_errores}</li>
          </ul>
        </div>
      </div>
      <button type="button" onClick={onTerminado} className="mt-6 rounded-lg bg-blue-600 px-4 py-2 text-white hover:bg-blue-700">
        Ver lista de alumnos
      </button>
    </section>
  );
}

function Cifra({ titulo, valor, tono }) {
  const colores = {
    verde: "text-green-700",
    ambar: "text-amber-700",
    rojo: "text-red-700",
  };
  return (
    <div className="rounded-lg border border-slate-200 p-4">
      <p className="text-sm text-slate-600">{titulo}</p>
      <p className={`mt-1 text-2xl font-semibold ${colores[tono]}`}>{valor}</p>
    </div>
  );
}
