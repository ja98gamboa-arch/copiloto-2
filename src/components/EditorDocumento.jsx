import { useEffect, useRef, useState } from "react";
import { ArrowDown, ArrowUp, RotateCcw } from "lucide-react";
import { api } from "../api.js";
import { FUENTES } from "./PlantillaPreview.jsx";

const BOTON = "inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-sm disabled:opacity-50";
const SOLO_LECTURA = new Set(["datos", "actividades"]);
const RETRASO_GUARDADO = 2000;
const ESTADOS = {
  pendiente: "Cambios sin guardar",
  guardando: "Guardando…",
  guardado: "Cambios guardados",
  error: "No se pudo guardar",
};
const PLANTILLA_BASE = {
  color: { principal: "1f3b57", acento: "2563eb", suave: "e8eef7", texto: "1f2937" },
  fuente_docx: "Arial",
  encabezado: "linea",
  tabla: "solida",
  numerar_secciones: false,
  espaciado: "normal",
};

const aTexto = (lista) => (lista || []).join("\n");
const aParrafos = (lista) => (lista || []).join("\n\n");
const desdeTexto = (texto) => texto.split("\n").map((l) => l.trim()).filter(Boolean);
const desdeParrafos = (texto) => texto.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean);

function borradorDesde(seccion) {
  return {
    clave: seccion.clave,
    titulo: seccion.titulo,
    parrafos: aParrafos(seccion.parrafos),
    items: aTexto(seccion.items),
    pendientes: aTexto(seccion.pendientes),
  };
}

function cuerpoDeGuardado(borradores) {
  const textos = {};
  borradores
    .filter((b) => !SOLO_LECTURA.has(b.clave))
    .forEach((b) => {
      textos[b.clave] = {
        titulo: b.titulo.trim() || "Sección",
        parrafos: desdeParrafos(b.parrafos),
        items: desdeTexto(b.items),
        pendientes: desdeTexto(b.pendientes),
      };
    });
  return { orden: borradores.map((b) => b.clave), textos };
}

function estiloEncabezado(plantilla) {
  const { color: c, encabezado } = plantilla;
  const base = { fontWeight: 700, fontSize: 16, color: `#${c.principal}`, marginBottom: 12 };
  if (encabezado === "banda") return { ...base, background: `#${c.principal}`, color: "#fff", padding: "6px 10px", borderRadius: 4 };
  if (encabezado === "tarjeta") return { ...base, background: `#${c.suave}`, borderLeft: `4px solid #${c.acento}`, padding: "6px 10px", borderRadius: 6 };
  if (encabezado === "linea") return { ...base, borderBottom: `2px solid #${c.acento}`, paddingBottom: 4 };
  return base;
}

function TablaVista({ filas, plantilla }) {
  const { tabla, color: c } = plantilla;
  const [cabecera, ...resto] = filas;
  const conCabecera = cabecera && cabecera[0] === "Momento";
  const celda = (indice) => {
    const base = { border: "1px solid #d1d5db", padding: "4px 6px", verticalAlign: "top", fontSize: 11 };
    if (tabla === "rejilla") return { ...base, border: "1px solid #000" };
    if (tabla === "rayas") return { ...base, border: "none", borderBottom: "1px solid #d1d5db" };
    if (tabla === "tarjeta") return { ...base, border: "none", background: `#${c.suave}`, borderBottom: "4px solid #fff" };
    return indice === 0 && conCabecera ? { ...base, background: `#${c.principal}`, color: "#fff", fontWeight: 600 } : base;
  };
  return (
    <table style={{ width: "100%", borderCollapse: "collapse", marginBottom: 8 }}>
      <tbody>
        {(conCabecera ? filas : resto).map((fila, i) => (
          <tr key={i}>
            {fila.map((texto, j) => (
              <td key={j} style={celda(i)}>{texto}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function DocumentoVivo({ borradores, tablas, plantilla, anexos = [] }) {
  const { color: c, numerar_secciones: numerar, fuente_docx: fuente, espaciado } = plantilla;
  const familia = FUENTES[fuente] || "Arial, sans-serif";
  const interlineado = { amplio: 1.8, normal: 1.4, compacto: 1.1 }[espaciado] || 1.4;
  return (
    <div style={{ background: "#fff", color: `#${c.texto}`, fontFamily: familia, fontSize: 12, lineHeight: interlineado, padding: 28, borderRadius: 8, boxShadow: "0 1px 3px rgba(0,0,0,.12)" }}>
      <div style={estiloEncabezado(plantilla)}>Planeación didáctica</div>
      {borradores.map((b, indice) => {
        const sec = SOLO_LECTURA.has(b.clave)
          ? tablas[b.clave] || { titulo: b.titulo, tabla: [], parrafos: [], items: [], pendientes: [] }
          : { titulo: b.titulo, parrafos: desdeParrafos(b.parrafos), items: desdeTexto(b.items), pendientes: desdeTexto(b.pendientes), tabla: [] };
        return (
          <section key={b.clave} style={{ marginBottom: 14 }}>
            <h4 style={{ fontWeight: 700, color: `#${c.principal}`, fontSize: 13, margin: "0 0 5px" }}>
              {numerar ? `${indice + 1}. ` : ""}{sec.titulo}
            </h4>
            {sec.pendientes.map((p) => (
              <span key={p} style={{ display: "inline-block", background: "#fef3c7", color: "#92400e", borderRadius: 4, padding: "1px 6px", marginRight: 6, fontSize: 10 }}>
                Pendiente: {p}
              </span>
            ))}
            {sec.parrafos.map((texto, i) => (
              <p key={i} style={{ margin: "0 0 6px", whiteSpace: "pre-line" }}>{texto}</p>
            ))}
            {sec.items.length > 0 && (
              <ul style={{ margin: "0 0 6px", paddingLeft: 18 }}>
                {sec.items.map((item, i) => <li key={i}>{item}</li>)}
              </ul>
            )}
            {sec.tabla.length > 0 && <TablaVista filas={sec.tabla} plantilla={plantilla} />}
          </section>
        );
      })}
      {anexos.length > 0 && (
        <section style={{ marginBottom: 14 }}>
          <h4 style={{ fontWeight: 700, color: `#${c.principal}`, fontSize: 13, margin: "0 0 5px" }}>
            {numerar ? `${borradores.length + 1}. ` : ""}Anexos
          </h4>
          {anexos.map((a, i) => (
            <div key={a.id} style={{ marginBottom: 6 }}>
              <p style={{ margin: "0 0 2px", fontWeight: 600 }}>Anexo {i + 1}. {a.nombre} ({a.asignatura}, {a.tipo.toUpperCase()})</p>
              <p style={{ margin: 0 }}>{a.extracto}</p>
            </div>
          ))}
        </section>
      )}
      <div style={{ marginTop: 16, paddingTop: 8, borderTop: `1px solid #${c.suave}`, color: `#${c.acento}`, fontSize: 9, textAlign: "center" }}>
        Generado con Copiloto Pedagógico. Revise el contenido antes de usarlo.
      </div>
    </div>
  );
}

export default function EditorDocumento({ planeacionId, iaDisponible, plantilla }) {
  const [borradores, setBorradores] = useState(null);
  const [tablas, setTablas] = useState({});
  const [editado, setEditado] = useState(false);
  const [aviso, setAviso] = useState("");
  const [estado, setEstado] = useState("");
  const [error, setError] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const [anexos, setAnexos] = useState([]);
  const [materiales, setMateriales] = useState([]);
  const [estadoAnexos, setEstadoAnexos] = useState("");
  const temporizador = useRef(null);
  const borradoresRef = useRef(null);
  const pls = { ...PLANTILLA_BASE, ...(plantilla || {}) };

  const aplicar = (r) => {
    const lista = r.secciones.filter((x) => x.clave !== "anexos").map(borradorDesde);
    borradoresRef.current = lista;
    setBorradores(lista);
    setTablas(Object.fromEntries(r.secciones.filter((s) => SOLO_LECTURA.has(s.clave)).map((s) => [s.clave, s])));
    setEditado(Boolean(r.editado));
    setAviso(r.aviso || "");
  };

  const cargar = (modo) => api(`/planeaciones/${planeacionId}/documento-editado?modo=${modo}`).then(aplicar);

  const cargarAnexos = () =>
    Promise.all([api(`/planeaciones/${planeacionId}/anexos`), api("/materiales")])
      .then(([anexosActuales, todos]) => {
        setAnexos(anexosActuales);
        setMateriales(todos);
      })
      .catch((err) => setError(err.message));

  async function cambiarAnexo(materialId, activo) {
    const anteriores = anexos;
    const material = materiales.find((m) => m.id === materialId);
    const siguientes = activo
      ? [...anexos, { ...material, extracto: "" }]
      : anexos.filter((a) => a.id !== materialId);
    setAnexos(siguientes);
    setEstadoAnexos("Guardando anexos...");
    setError("");
    try {
      setAnexos(await api(`/planeaciones/${planeacionId}/anexos`, { method: "PUT", body: { material_ids: siguientes.map((a) => a.id) } }));
      setEstadoAnexos("Anexos guardados");
    } catch (err) {
      setAnexos(anteriores);
      setEstadoAnexos("");
      setError(err.message);
    }
  }


  const guardarAhora = async (lista) => {
    setEstado("guardando");
    try {
      await api(`/planeaciones/${planeacionId}/documento-editado`, { method: "PUT", body: cuerpoDeGuardado(lista) });
      setEditado(true);
      setEstado("guardado");
      setError("");
    } catch (err) {
      setEstado("error");
      setError(err.message);
    }
  };

  useEffect(() => {
    let vigente = true;
    setError("");
    cargar("manual").catch((err) => vigente && setError(err.message));
    cargarAnexos();
    return () => {
      vigente = false;
      if (temporizador.current) {
        clearTimeout(temporizador.current);
        temporizador.current = null;
        if (borradoresRef.current) {
          api(`/planeaciones/${planeacionId}/documento-editado`, { method: "PUT", body: cuerpoDeGuardado(borradoresRef.current) }).catch(() => {});
        }
      }
    };
  }, [planeacionId]);

  const programarGuardado = (lista) => {
    borradoresRef.current = lista;
    setBorradores(lista);
    setEstado("pendiente");
    clearTimeout(temporizador.current);
    temporizador.current = setTimeout(() => {
      temporizador.current = null;
      guardarAhora(borradoresRef.current);
    }, RETRASO_GUARDADO);
  };

  const cambiar = (clave, campo, valor) =>
    programarGuardado(borradores.map((b) => (b.clave === clave ? { ...b, [campo]: valor } : b)));

  const mover = (indice, sentido) => {
    const destino = indice + sentido;
    if (destino < 0 || destino >= borradores.length) return;
    const lista = [...borradores];
    [lista[indice], lista[destino]] = [lista[destino], lista[indice]];
    programarGuardado(lista);
  };

  const regenerar = async (modo) => {
    if (!window.confirm("Se descartarán los cambios de texto de este documento. ¿Continuar?")) return;
    clearTimeout(temporizador.current);
    temporizador.current = null;
    setOcupado(true);
    setError("");
    try {
      await api(`/planeaciones/${planeacionId}/documento-editado`, { method: "DELETE" });
      await cargar(modo);
      setEstado("");
    } catch (err) {
      setError(err.message);
    } finally {
      setOcupado(false);
    }
  };

  if (!borradores) {
    return <p className="text-sm text-slate-500">{error || "Cargando el documento..."}</p>;
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4">
        <div>
          <h2 className="text-lg font-semibold">Documento de la planeación</h2>
          <p className="text-sm text-slate-500">
            {editado ? "Documento editado por usted." : "Texto generado a partir de sus datos."} {estado && <span className="ml-1 font-medium">{ESTADOS[estado]}</span>}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" className={`${BOTON} border-slate-300 bg-white`} disabled={ocupado} onClick={() => regenerar("manual")}>
            <RotateCcw size={16} /> Regenerar con mis datos
          </button>
          <button type="button" className={`${BOTON} border-slate-300 bg-white`} disabled={ocupado || !iaDisponible} onClick={() => regenerar("ia")} title={iaDisponible ? "" : "La IA no está configurada"}>
            <RotateCcw size={16} /> Regenerar con IA
          </button>
        </div>
      </div>

      {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {aviso && <p className="rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700">{aviso}</p>}
      <p className="text-xs text-slate-500">
        Los cambios de la planeación no actualizan el texto que ya editó. Use “Regenerar” para volver a generarlo.
      </p>

      <div className="grid gap-5 xl:grid-cols-2">
        <div className="space-y-3">
          {borradores.map((b, indice) => (
            <div key={b.clave} className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="mb-3 flex items-center justify-between gap-2">
                <span className="text-sm font-semibold text-slate-700">{b.titulo}</span>
                <div className="flex gap-1">
                  <button type="button" aria-label="Subir sección" className="rounded border border-slate-300 p-1 disabled:opacity-40" disabled={indice === 0} onClick={() => mover(indice, -1)}>
                    <ArrowUp size={14} />
                  </button>
                  <button type="button" aria-label="Bajar sección" className="rounded border border-slate-300 p-1 disabled:opacity-40" disabled={indice === borradores.length - 1} onClick={() => mover(indice, 1)}>
                    <ArrowDown size={14} />
                  </button>
                </div>
              </div>

              {SOLO_LECTURA.has(b.clave) ? (
                <p className="text-sm text-slate-500">Esta tabla se toma de los datos de la planeación y no se edita como texto.</p>
              ) : (
                <div className="space-y-3">
                  <label className="block text-sm">
                    <span className="mb-1 block text-slate-600">Título</span>
                    <input className="w-full rounded-lg border border-slate-300 px-3 py-2" value={b.titulo} maxLength={120} onChange={(e) => cambiar(b.clave, "titulo", e.target.value)} />
                  </label>
                  <label className="block text-sm">
                    <span className="mb-1 block text-slate-600">Texto <span className="text-xs text-slate-400">(separe los párrafos con una línea en blanco)</span></span>
                    <textarea className="w-full rounded-lg border border-slate-300 px-3 py-2" rows={5} value={b.parrafos} onChange={(e) => cambiar(b.clave, "parrafos", e.target.value)} />
                  </label>
                  <label className="block text-sm">
                    <span className="mb-1 block text-slate-600">Lista <span className="text-xs text-slate-400">(un elemento por línea)</span></span>
                    <textarea className="w-full rounded-lg border border-slate-300 px-3 py-2" rows={3} value={b.items} onChange={(e) => cambiar(b.clave, "items", e.target.value)} />
                  </label>
                  <label className="block text-sm">
                    <span className="mb-1 block text-slate-600">Pendientes <span className="text-xs text-slate-400">(uno por línea; bórrelo al completar el dato)</span></span>
                    <textarea className="w-full rounded-lg border border-slate-300 px-3 py-2" rows={2} value={b.pendientes} onChange={(e) => cambiar(b.clave, "pendientes", e.target.value)} />
                  </label>
                </div>
              )}
            </div>
          ))}
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-sm font-semibold text-slate-700">Anexos</span>
              {estadoAnexos && <span className="text-xs text-slate-500">{estadoAnexos}</span>}
            </div>
            <p className="mb-3 text-xs text-slate-500">Marque los materiales de clase que se incluyen al final del documento.</p>
            {materiales.length === 0 ? (
              <p className="text-sm text-slate-500">Todavía no hay materiales. Súbalos en Materiales de clase.</p>
            ) : (
              <ul className="space-y-2">
                {materiales.map((m) => (
                  <li key={m.id}>
                    <label className="flex items-center gap-2 text-sm">
                      <input
                        type="checkbox"
                        checked={anexos.some((a) => a.id === m.id)}
                        onChange={(e) => cambiarAnexo(m.id, e.target.checked)}
                      />
                      <span>{m.nombre} <span className="text-xs text-slate-400">({m.asignatura})</span></span>
                    </label>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div className="xl:sticky xl:top-4 xl:self-start">
          <p className="mb-2 text-sm font-medium text-slate-600">Vista previa</p>
          <DocumentoVivo borradores={borradores} tablas={tablas} plantilla={pls} anexos={anexos} />
        </div>
      </div>
    </div>
  );
}
