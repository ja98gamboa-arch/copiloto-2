import { useEffect, useState } from "react";
import { Check, Download, FileText, Sparkles, Trash2, Upload, X } from "lucide-react";
import { api, getToken } from "../api.js";
import { BASE } from "../config.js";
import { descargar } from "../descargas.js";
import { leerConOcr } from "../ocr.js";

const ENTRADA = "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500";

async function peticion(ruta, { method = "GET", body, form } = {}) {
  const cabeceras = {};
  const token = getToken();
  if (token) cabeceras.Authorization = `Bearer ${token}`;
  const init = { method, headers: cabeceras };
  if (form) {
    init.body = form;
  } else if (body !== undefined) {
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
  return r;
}

function Sugerencias({ items, onUsar, onRechazar }) {
  if (!items?.length) return null;
  return (
    <ul className="mt-2 space-y-2">
      {items.map((texto, i) => (
        <li key={`${i}-${texto}`} className="flex items-start gap-2 rounded-md bg-white p-2 text-sm ring-1 ring-slate-200">
          <p className="flex-1 whitespace-pre-line">{texto}</p>
          <button type="button" title="Usar" onClick={() => onUsar(texto, i)} className="rounded-md p-1 text-emerald-700 hover:bg-emerald-50">
            <Check size={16} />
          </button>
          <button type="button" title="Rechazar" onClick={() => onRechazar(i)} className="rounded-md p-1 text-slate-500 hover:bg-slate-100">
            <X size={16} />
          </button>
        </li>
      ))}
    </ul>
  );
}

function Detalle({ formatoId, onVolver, onCambio, avisoInicial = "" }) {
  const [formato, setFormato] = useState(null);
  const [asignaciones, setAsignaciones] = useState({});
  const [etiquetas, setEtiquetas] = useState({});
  const [quitados, setQuitados] = useState([]);
  const [nombre, setNombre] = useState("");
  const [planeaciones, setPlaneaciones] = useState([]);
  const [planeacionId, setPlaneacionId] = useState("");
  const [vista, setVista] = useState(null);
  const [valores, setValores] = useState({});
  const [iaDisponible, setIaDisponible] = useState(false);
  const [sugerencias, setSugerencias] = useState({});
  const [aviso, setAviso] = useState({ tipo: avisoInicial ? "aviso" : "", texto: avisoInicial });
  const [confirmandoBorrar, setConfirmandoBorrar] = useState(false);

  useEffect(() => {
    api(`/formatos/${formatoId}`)
      .then((f) => {
        setFormato(f);
        setNombre(f.nombre);
        setAsignaciones(Object.fromEntries(f.campos.map((c) => [c.id, c.campo_planeacion || ""])));
        setEtiquetas(Object.fromEntries(f.campos.map((c) => [c.id, c.etiqueta])));
      })
      .catch((err) => setAviso({ tipo: "error", texto: err.message }));
    api("/planeaciones").then(setPlaneaciones).catch(() => {});
    api("/ia/estado").then((e) => setIaDisponible(Boolean(e.configurada))).catch(() => {});
  }, [formatoId]);

  async function guardarAsignaciones() {
    try {
      const actualizado = await api(`/formatos/${formatoId}`, {
        method: "PUT",
        body: {
          nombre,
          campos: formato.campos.map((c) => ({
            id: c.id,
            campo_planeacion: asignaciones[c.id] || null,
            etiqueta: etiquetas[c.id] !== c.etiqueta ? etiquetas[c.id] : null,
            eliminar: quitados.includes(c.id),
          })),
        },
      });
      setQuitados([]);
      setFormato(actualizado);
      setAviso({ tipo: "ok", texto: "Asignaciones guardadas." });
      onCambio();
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  async function verVistaPrevia() {
    if (!planeacionId) return;
    try {
      const datos = await api(`/formatos/${formatoId}/vista-previa?planeacion_id=${planeacionId}`);
      setVista(datos);
      setValores(Object.fromEntries(datos.campos.map((c) => [c.id, c.valor])));
      setSugerencias({});
      setAviso({ tipo: "", texto: "" });
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  async function pedirSugerencias(campoId) {
    try {
      const r = await api(`/formatos/${formatoId}/sugerir`, {
        method: "POST",
        body: { planeacion_id: Number(planeacionId), campo_id: campoId },
      });
      setSugerencias((s) => ({ ...s, [campoId]: r.estado === "ok" ? r.sugerencias : [] }));
      if (r.estado !== "ok") setAviso({ tipo: "aviso", texto: r.mensaje || "Sin sugerencias." });
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  async function generar() {
    try {
      await descargar(`/formatos/${formatoId}/generar`, {
        method: "POST",
        body: { planeacion_id: Number(planeacionId), valores },
        nombrePorDefecto: `planeacion.${formato.tipo}`,
      });
      setAviso({ tipo: "ok", texto: "Documento generado. Revise el archivo antes de entregarlo." });
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  async function eliminar() {
    try {
      await api(`/formatos/${formatoId}`, { method: "DELETE" });
      onCambio();
      onVolver();
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  if (!formato) {
    return <p className="text-slate-500">{aviso.texto || "Cargando formato..."}</p>;
  }

  return (
    <section className="max-w-5xl space-y-6">
      <button type="button" onClick={onVolver} className="text-sm text-blue-700 hover:underline">← Volver a formatos</button>
      <header>
        <h1 className="text-2xl font-semibold">{formato.nombre}</h1>
        <p className="text-sm text-slate-500">Formato {formato.tipo.toUpperCase()} · {formato.numero_campos} campos detectados. El archivo original no se modifica.</p>
      </header>

      {aviso.texto && (
        <p className={`rounded-lg px-3 py-2 text-sm ${aviso.tipo === "error" ? "bg-red-50 text-red-700" : aviso.tipo === "ok" ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-800"}`}>
          {aviso.texto}
        </p>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="mb-3 font-semibold">1. Asigne cada campo a un dato de la planeación</h2>
        <label className="mb-4 block text-sm">
          <span className="mb-1 block font-medium text-slate-700">Nombre del formato</span>
          <input className={ENTRADA} maxLength={120} value={nombre} onChange={(e) => setNombre(e.target.value)} />
        </label>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-slate-500">
                <th className="py-2 pr-4 font-medium">Etiqueta en el formato</th>
                <th className="py-2 pr-4 font-medium">Dato de la planeación</th>
                <th className="py-2 font-medium"></th>
              </tr>
            </thead>
            <tbody>
              {formato.campos.map((c) => {
                const quitado = quitados.includes(c.id);
                return (
                  <tr key={c.id} className={`border-b last:border-0 ${quitado ? "opacity-50" : ""}`}>
                    <td className="py-2 pr-4">
                      <input
                        className={ENTRADA}
                        maxLength={60}
                        disabled={quitado}
                        value={etiquetas[c.id] ?? ""}
                        onChange={(e) => setEtiquetas((v) => ({ ...v, [c.id]: e.target.value }))}
                      />
                    </td>
                    <td className="py-2 pr-4">
                      <select
                        className={ENTRADA}
                        disabled={quitado}
                        value={asignaciones[c.id] || ""}
                        onChange={(e) => setAsignaciones((a) => ({ ...a, [c.id]: e.target.value }))}
                      >
                        <option value="">Sin asignar (llenar a mano)</option>
                        {formato.campos_planeacion.map((o) => (
                          <option key={o.clave} value={o.clave}>{o.nombre}</option>
                        ))}
                      </select>
                    </td>
                    <td className="py-2 text-right">
                      <button
                        type="button"
                        onClick={() => setQuitados((q) => (q.includes(c.id) ? q.filter((x) => x !== c.id) : [...q, c.id]))}
                        className="rounded-md px-2 py-1 text-xs text-slate-600 hover:bg-slate-100"
                      >
                        {quitado ? "Deshacer" : "Quitar"}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <button type="button" onClick={guardarAsignaciones} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700">
            Guardar asignaciones
          </button>
          {confirmandoBorrar ? (
            <button type="button" onClick={eliminar} className="rounded-lg bg-red-600 px-3 py-2 text-sm text-white hover:bg-red-700">
              Confirmar eliminación
            </button>
          ) : (
            <button type="button" onClick={() => setConfirmandoBorrar(true)} className="flex items-center gap-1 rounded-lg border border-red-300 px-3 py-2 text-sm text-red-700 hover:bg-red-50">
              <Trash2 size={14} /> Eliminar formato
            </button>
          )}
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="mb-3 font-semibold">2. Elija la planeación y revise antes de generar</h2>
        <div className="flex flex-wrap items-end gap-3">
          <label className="block flex-1 min-w-[220px] text-sm">
            <span className="mb-1 block font-medium text-slate-700">Planeación</span>
            <select className={ENTRADA} value={planeacionId} onChange={(e) => { setPlaneacionId(e.target.value); setVista(null); }}>
              <option value="">Seleccione una planeación</option>
              {planeaciones.map((p) => (
                <option key={p.id} value={p.id}>{p.titulo} · {p.grupo_nombre}</option>
              ))}
            </select>
          </label>
          <button type="button" disabled={!planeacionId} onClick={verVistaPrevia} className="rounded-lg border border-slate-300 px-4 py-2 text-sm hover:bg-slate-50 disabled:opacity-50">
            Ver vista previa
          </button>
        </div>

        {vista && (
          <div className="mt-5 space-y-3">
            {vista.campos.map((c) => (
              <div key={c.id} className="rounded-lg border border-slate-200 p-3">
                <div className="mb-1 flex items-center justify-between gap-2">
                  <span className="text-sm font-medium text-slate-700">{c.etiqueta}</span>
                  {iaDisponible && (
                    <button type="button" onClick={() => pedirSugerencias(c.id)} className="flex items-center gap-1 text-xs font-medium text-blue-700 hover:underline">
                      <Sparkles size={14} /> Sugerir con IA
                    </button>
                  )}
                </div>
                <textarea
                  className={ENTRADA}
                  rows={2}
                  value={valores[c.id] ?? ""}
                  onChange={(e) => setValores((v) => ({ ...v, [c.id]: e.target.value }))}
                />
                <Sugerencias
                  items={sugerencias[c.id]}
                  onUsar={(texto) => {
                    setValores((v) => ({ ...v, [c.id]: texto }));
                    setSugerencias((s) => ({ ...s, [c.id]: [] }));
                  }}
                  onRechazar={(i) => setSugerencias((s) => ({ ...s, [c.id]: s[c.id].filter((_, j) => j !== i) }))}
                />
              </div>
            ))}
            <div className="flex items-center justify-between">
              <p className="text-xs text-slate-500">Los campos vacíos quedan vacíos en el documento final.</p>
              <button type="button" onClick={generar} className="flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700">
                <Download size={16} /> Generar documento
              </button>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}

export default function Formatos() {
  const [formatos, setFormatos] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [abierto, setAbierto] = useState(null);
  const [nombre, setNombre] = useState("");
  const [archivo, setArchivo] = useState(null);
  const [subiendo, setSubiendo] = useState(false);
  const [avisoSubida, setAvisoSubida] = useState("");

  async function cargar() {
    try {
      setFormatos(await api("/formatos"));
      setError("");
    } catch (err) {
      setError(err.message);
    } finally {
      setCargando(false);
    }
  }

  useEffect(() => {
    cargar();
  }, []);

  async function subir(evento) {
    evento.preventDefault();
    if (!archivo || !nombre.trim()) return;
    setSubiendo(true);
    setError("");
    try {
      const datos = new FormData();
      datos.append("nombre", nombre.trim());
      datos.append("archivo", archivo);
      const extension = archivo.name.toLowerCase().split(".").pop();
      if (["png", "jpg", "jpeg", "pdf"].includes(extension)) {
        try {
          setAvisoSubida("Leyendo el formato con OCR en su equipo...");
          const lectura = await leerConOcr(archivo, extension, (estado, progreso) =>
            setAvisoSubida(`Leyendo el formato con OCR en su equipo: ${Math.round(progreso * 100)}%`),
          );
          if (lectura) datos.append("lineas_ocr", JSON.stringify(lectura.lineas));
        } catch (error) {
          // Si el OCR local no funciona, el servidor lo intenta con su OCR o con la IA.
          console.warn("OCR en el navegador no disponible:", error);
        }
      }
      const r = await peticion("/formatos", { method: "POST", form: datos });
      const nuevo = await r.json();
      setAvisoSubida(
        nuevo.origen === "ocr" || nuevo.origen === "ia"
          ? `El formato se leyó con ${nuevo.origen === "ocr" ? "OCR" : "IA"} y se convirtió en Word. Revise los campos antes de generar documentos.`
          : "",
      );
      setNombre("");
      setArchivo(null);
      evento.target.reset();
      await cargar();
      setAbierto(nuevo.id);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubiendo(false);
    }
  }

  if (abierto) {
    return (
      <Detalle
        key={abierto}
        formatoId={abierto}
        avisoInicial={avisoSubida}
        onVolver={() => {
          setAvisoSubida("");
          setAbierto(null);
        }}
        onCambio={cargar}
      />
    );
  }

  return (
    <section className="max-w-5xl">
      <header className="mb-6">
        <h1 className="text-2xl font-semibold">Formatos</h1>
        <p className="text-slate-600">
          Suba su formato de planeación en Word (.docx), Excel (.xlsx), PDF o imagen (.png, .jpg). Si es escaneado, la app lo lee y lo convierte en Word.
          Después detecta los campos y los llena con los datos de la planeación.
        </p>
      </header>

      {error && <p className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}

      <form onSubmit={subir} className="mb-6 grid gap-3 rounded-xl border border-slate-200 bg-white p-4 md:grid-cols-[1fr_1fr_auto]">
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-slate-700">Nombre del formato</span>
          <input className={ENTRADA} maxLength={120} value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Formato de la escuela" />
        </label>
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-slate-700">Archivo (máximo 15 MB)</span>
          <input type="file" accept=".docx,.xlsx,.pdf,.png,.jpg,.jpeg" className={ENTRADA} onChange={(e) => setArchivo(e.target.files?.[0] || null)} />
        </label>
        <button
          type="submit"
          disabled={subiendo || !archivo || !nombre.trim()}
          className="flex items-center justify-center gap-2 self-end rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          <Upload size={16} /> {subiendo ? "Subiendo..." : "Subir formato"}
        </button>
      </form>

      {cargando ? (
        <p className="text-slate-500">Cargando formatos...</p>
      ) : formatos.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-slate-500">
          <FileText className="mx-auto mb-2 text-slate-400" size={28} />
          Todavía no tiene formatos propios.
        </div>
      ) : (
        <ul className="grid gap-3 md:grid-cols-2">
          {formatos.map((f) => (
            <li key={f.id}>
              <button type="button" onClick={() => setAbierto(f.id)} className="w-full rounded-xl border border-slate-200 bg-white p-4 text-left hover:border-blue-500">
                <p className="font-semibold text-slate-900">{f.nombre}</p>
                <p className="text-sm text-slate-600">{f.tipo.toUpperCase()} · {f.numero_campos} campos</p>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
