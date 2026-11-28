import { useEffect, useRef, useState } from "react";
import { ArrowLeft, Check, CheckCircle2, Download, Eye, FileText, Pencil, RotateCcw, Save, Sparkles, X } from "lucide-react";
import { api } from "../api.js";
import { descargar } from "../descargas.js";
import EditorDocumento from "./EditorDocumento.jsx";
import { plantillaGuardada } from "../plantillas.js";

const PAUSA_AUTOGUARDADO_MS = 2000;

const VACIO = {
  asignatura: "",
  titulo: "",
  temas: "",
  fecha_inicio: "",
  fecha_fin: "",
  duracion_sesiones: "",
  proposito: "",
  objetivos: "",
  aprendizajes_esperados: "",
  contenidos: "",
  actividades_inicio: "",
  actividades_desarrollo: "",
  actividades_cierre: "",
  recursos: "",
  estrategias: "",
  criterios_evaluacion: "",
  instrumentos: "",
  observaciones: "",
  adecuaciones: "",
  estado: "borrador",
};

const lineas = (texto) => texto.split("\n").map((s) => s.trim()).filter(Boolean);

function aPayload(f) {
  return {
    asignatura: f.asignatura.trim(),
    titulo: f.titulo.trim(),
    temas: lineas(f.temas),
    fecha_inicio: f.fecha_inicio || null,
    fecha_fin: f.fecha_fin || null,
    duracion_sesiones: f.duracion_sesiones ? Number(f.duracion_sesiones) : null,
    proposito: f.proposito,
    objetivos: f.objetivos,
    aprendizajes_esperados: lineas(f.aprendizajes_esperados),
    contenidos: lineas(f.contenidos),
    actividades: {
      inicio: lineas(f.actividades_inicio),
      desarrollo: lineas(f.actividades_desarrollo),
      cierre: lineas(f.actividades_cierre),
    },
    recursos: lineas(f.recursos),
    estrategias: f.estrategias,
    criterios_evaluacion: f.criterios_evaluacion,
    instrumentos: lineas(f.instrumentos),
    observaciones: f.observaciones,
    adecuaciones: f.adecuaciones,
    estado: f.estado,
  };
}

function aFormulario(p) {
  const texto = (lista) => (lista || []).join("\n");
  return {
    asignatura: p.asignatura || "",
    titulo: p.titulo || "",
    temas: texto(p.temas),
    fecha_inicio: p.fecha_inicio || "",
    fecha_fin: p.fecha_fin || "",
    duracion_sesiones: p.duracion_sesiones ?? "",
    proposito: p.proposito || "",
    objetivos: p.objetivos || "",
    aprendizajes_esperados: texto(p.aprendizajes_esperados),
    contenidos: texto(p.contenidos),
    actividades_inicio: texto(p.actividades?.inicio),
    actividades_desarrollo: texto(p.actividades?.desarrollo),
    actividades_cierre: texto(p.actividades?.cierre),
    recursos: texto(p.recursos),
    estrategias: p.estrategias || "",
    criterios_evaluacion: p.criterios_evaluacion || "",
    instrumentos: texto(p.instrumentos),
    observaciones: p.observaciones || "",
    adecuaciones: p.adecuaciones || "",
    estado: p.estado || "borrador",
  };
}

function Campo({ etiqueta, children, className = "", extra = null }) {
  return (
    <div className={`block ${className}`}>
      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">{etiqueta}</span>
        {children}
      </label>
      {extra}
    </div>
  );
}

function PanelIA({ campo, acciones, textoActual, base, onAceptar }) {
  const [abierto, setAbierto] = useState(false);
  const [accionId, setAccionId] = useState(acciones[0].id);
  const [sugerencias, setSugerencias] = useState([]);
  const [cargando, setCargando] = useState(false);
  const [aviso, setAviso] = useState("");

  const accion = acciones.find((a) => a.id === accionId) || acciones[0];
  const sinTexto = accion.requiere_texto && !textoActual.trim();

  async function pedir() {
    setCargando(true);
    setAviso("");
    setSugerencias([]);
    try {
      const r = await api("/ia/planeacion/sugerir", {
        method: "POST",
        body: { ...base, campo, accion: accion.id, texto_actual: textoActual },
      });
      if (r.estado === "ok") setSugerencias(r.sugerencias);
      else setAviso(r.mensaje || "No hubo sugerencias.");
    } catch (err) {
      setAviso(err.message);
    } finally {
      setCargando(false);
    }
  }

  function quitar(indice) {
    setSugerencias((lista) => lista.filter((_, i) => i !== indice));
  }

  if (!abierto) {
    return (
      <button
        type="button"
        onClick={() => setAbierto(true)}
        className="mt-2 flex items-center gap-1 text-xs font-medium text-blue-700 hover:underline"
      >
        <Sparkles size={14} /> Sugerir con IA
      </button>
    );
  }

  return (
    <div className="mt-2 rounded-lg border border-blue-200 bg-blue-50/40 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <select
          className="rounded-md border border-slate-300 bg-white px-2 py-1 text-xs"
          value={accion.id}
          onChange={(e) => {
            setAccionId(e.target.value);
            setSugerencias([]);
            setAviso("");
          }}
        >
          {acciones.map((a) => (
            <option key={a.id} value={a.id}>{a.nombre}</option>
          ))}
        </select>
        <button
          type="button"
          onClick={pedir}
          disabled={cargando || sinTexto}
          className="rounded-md bg-blue-600 px-3 py-1 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {cargando ? "Pidiendo..." : "Pedir sugerencias"}
        </button>
        <button type="button" onClick={() => setAbierto(false)} className="ml-auto text-xs text-slate-500 hover:underline">
          Cerrar
        </button>
      </div>
      {sinTexto && <p className="mt-2 text-xs text-slate-500">Escriba primero el texto que quiere mejorar en esta sección.</p>}
      {aviso && <p className="mt-2 text-xs text-amber-700">{aviso}</p>}
      {sugerencias.length > 0 && (
        <ul className="mt-3 space-y-2">
          {sugerencias.map((texto, indice) => (
            <li key={`${indice}-${texto}`} className="flex items-start gap-2 rounded-md bg-white p-2 text-sm text-slate-800 ring-1 ring-slate-200">
              <p className="flex-1 whitespace-pre-line">{texto}</p>
              <button
                type="button"
                title="Aceptar"
                onClick={() => {
                  onAceptar(texto, accion.modo);
                  quitar(indice);
                }}
                className="rounded-md p-1 text-emerald-700 hover:bg-emerald-50"
              >
                <Check size={16} />
              </button>
              <button type="button" title="Rechazar" onClick={() => quitar(indice)} className="rounded-md p-1 text-slate-500 hover:bg-slate-100">
                <X size={16} />
              </button>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-2 text-[11px] text-slate-500">Nada se guarda hasta que acepte una sugerencia.</p>
    </div>
  );
}

const ENTRADA = "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500";

function Seccion({ titulo, children }) {
  return (
    <fieldset className="rounded-xl border border-slate-200 bg-white p-5">
      <legend className="px-1 text-sm font-semibold text-slate-800">{titulo}</legend>
      <div className="grid gap-4 md:grid-cols-2">{children}</div>
    </fieldset>
  );
}

function BloquePrevia({ titulo, valor }) {
  const items = Array.isArray(valor) ? valor : null;
  const vacio = items ? items.length === 0 : !valor || !String(valor).trim();
  if (vacio) return null;
  return (
    <section className="mt-5">
      <h3 className="mb-1 text-sm font-semibold uppercase tracking-wide text-slate-500">{titulo}</h3>
      {items ? (
        <ul className="list-disc space-y-1 pl-5 text-sm text-slate-800">
          {items.map((i) => (
            <li key={i}>{i}</li>
          ))}
        </ul>
      ) : (
        <p className="whitespace-pre-line text-sm text-slate-800">{valor}</p>
      )}
    </section>
  );
}

function VistaPrevia({ form, institucion, grupo }) {
  const actividades = [
    ["Inicio", lineas(form.actividades_inicio)],
    ["Desarrollo", lineas(form.actividades_desarrollo)],
    ["Cierre", lineas(form.actividades_cierre)],
  ].filter(([, items]) => items.length);

  return (
    <article className="mx-auto max-w-3xl rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
      <p className="text-xs text-slate-500">{[institucion, grupo, form.asignatura].filter(Boolean).join(" · ")}</p>
      <h2 className="mt-1 text-xl font-semibold text-slate-900">{form.titulo || "Sin título"}</h2>
      <p className="mt-1 text-sm text-slate-600">
        {form.fecha_inicio || form.fecha_fin
          ? `Del ${form.fecha_inicio || "—"} al ${form.fecha_fin || "—"}`
          : "Sin fechas"}
        {form.duracion_sesiones ? ` · ${form.duracion_sesiones} sesiones` : ""}
      </p>
      <BloquePrevia titulo="Temas" valor={lineas(form.temas)} />
      <BloquePrevia titulo="Propósito" valor={form.proposito} />
      <BloquePrevia titulo="Objetivos" valor={form.objetivos} />
      <BloquePrevia titulo="Aprendizajes esperados" valor={lineas(form.aprendizajes_esperados)} />
      <BloquePrevia titulo="Contenidos" valor={lineas(form.contenidos)} />
      {actividades.length > 0 && (
        <section className="mt-5">
          <h3 className="mb-1 text-sm font-semibold uppercase tracking-wide text-slate-500">Actividades</h3>
          {actividades.map(([etapa, items]) => (
            <div key={etapa} className="mt-2">
              <p className="text-sm font-medium text-slate-700">{etapa}</p>
              <ul className="list-disc space-y-1 pl-5 text-sm text-slate-800">
                {items.map((i) => (
                  <li key={i}>{i}</li>
                ))}
              </ul>
            </div>
          ))}
        </section>
      )}
      <BloquePrevia titulo="Recursos didácticos" valor={lineas(form.recursos)} />
      <BloquePrevia titulo="Estrategias de enseñanza" valor={form.estrategias} />
      <BloquePrevia titulo="Criterios de evaluación" valor={form.criterios_evaluacion} />
      <BloquePrevia titulo="Instrumentos" valor={lineas(form.instrumentos)} />
      <BloquePrevia titulo="Observaciones" valor={form.observaciones} />
      <BloquePrevia titulo="Adecuaciones" valor={form.adecuaciones} />
    </article>
  );
}

export default function EditorPlaneacion({ planeacionId, instituciones, grupos, onVolver }) {
  const [id, setId] = useState(planeacionId);
  const [form, setForm] = useState(VACIO);
  const [institucionId, setInstitucionId] = useState(String(instituciones[0]?.id ?? ""));
  const [grupoId, setGrupoId] = useState("");
  const [infoGuardada, setInfoGuardada] = useState(null);
  const [vista, setVista] = useState("editar");
  const [estadoGuardado, setEstadoGuardado] = useState("");
  const [error, setError] = useState("");
  const [guardando, setGuardando] = useState(false);
  const [acciones, setAcciones] = useState({});
  const [iaDisponible, setIaDisponible] = useState(false);
  const [plantillas, setPlantillas] = useState([]);
  const [plantilla, setPlantilla] = useState(plantillaGuardada);
  const sucio = useRef(false);
  const cargadoId = useRef(null);

  useEffect(() => {
    api("/ia/estado")
      .then((e) => setIaDisponible(Boolean(e.configurada)))
      .catch(() => setIaDisponible(false));
    api("/ia/planeacion/acciones")
      .then(setAcciones)
      .catch(() => setAcciones({}));
  }, []);

  const gruposDeInstitucion = grupos.filter((g) => String(g.institucion_id) === institucionId);
  const valido =
    form.asignatura.trim() &&
    form.titulo.trim() &&
    !(form.fecha_inicio && form.fecha_fin && form.fecha_fin < form.fecha_inicio) &&
    (id || grupoId);

  useEffect(() => {
    if (!id || cargadoId.current === id) return;
    cargadoId.current = id;
    api(`/planeaciones/${id}`)
      .then((p) => {
        setForm(aFormulario(p));
        setInfoGuardada({ institucion: p.institucion_nombre, grupo: p.grupo_nombre });
        setEstadoGuardado("");
      })
      .catch((err) => setError(err.message));
  }, [id]);

  useEffect(() => {
    if (id) return;
    if (!gruposDeInstitucion.some((g) => String(g.id) === grupoId)) {
      setGrupoId(gruposDeInstitucion[0] ? String(gruposDeInstitucion[0].id) : "");
    }
  }, [institucionId, grupos]);

  async function guardar(datos = form) {
    if (!valido) {
      setError("Complete asignatura, título y un grupo válido. Revise que la fecha de fin no sea anterior a la de inicio.");
      return false;
    }
    sucio.current = false;
    setGuardando(true);
    setEstadoGuardado("Guardando…");
    try {
      if (id) {
        await api(`/planeaciones/${id}`, { method: "PUT", body: aPayload(datos) });
      } else {
        const creada = await api("/planeaciones", {
          method: "POST",
          body: { group_id: Number(grupoId), ...aPayload(datos) },
        });
        cargadoId.current = creada.id;
        setId(creada.id);
        setInfoGuardada({ institucion: creada.institucion_nombre, grupo: creada.grupo_nombre });
      }
      setError("");
      setEstadoGuardado(`Guardado a las ${new Date().toLocaleTimeString("es-MX", { hour: "2-digit", minute: "2-digit" })}`);
      return true;
    } catch (err) {
      sucio.current = true;
      setError(err.message);
      setEstadoGuardado("No se guardó");
      return false;
    } finally {
      setGuardando(false);
    }
  }

  // Autoguardado: solo cuando ya existe la planeación y hay cambios pendientes.
  useEffect(() => {
    api("/planeaciones/plantillas")
      .then((lista) => setPlantillas(lista))
      .catch(() => setPlantillas([]));
  }, []);

  useEffect(() => {
    if (!id || !sucio.current || !valido) return;
    const temporizador = setTimeout(() => guardar(), PAUSA_AUTOGUARDADO_MS);
    return () => clearTimeout(temporizador);
  }, [form]);

  function aplicarSugerencia(campo, texto, modo) {
    if (modo === "reemplazar") {
      cambiar(campo, texto);
      return;
    }
    cambiar(campo, form[campo].trim() ? `${form[campo].replace(/\s+$/, "")}\n${texto}` : texto);
  }

  function ia(campo) {
    const lista = acciones[campo];
    if (!iaDisponible || !lista?.length) return null;
    const base = id
      ? { planeacion_id: id, group_id: null }
      : { planeacion_id: null, group_id: Number(grupoId) || null };
    return (
      <PanelIA
        key={campo}
        campo={campo}
        acciones={lista}
        textoActual={form[campo] || ""}
        base={{ ...base, asignatura: form.asignatura, titulo: form.titulo, temas: lineas(form.temas) }}
        onAceptar={(texto, modo) => aplicarSugerencia(campo, texto, modo)}
      />
    );
  }

  function cambiar(campo, valor) {
    sucio.current = true;
    setEstadoGuardado("Cambios sin guardar");
    setForm((f) => ({ ...f, [campo]: valor }));
  }

  async function cambiarEstado(nuevo) {
    const datos = { ...form, estado: nuevo };
    setForm(datos);
    await guardar(datos);
  }

  async function volver() {
    if (sucio.current && valido) await guardar();
    onVolver();
  }

  const institucionNombre = infoGuardada?.institucion ?? instituciones.find((i) => String(i.id) === institucionId)?.nombre;
  const grupoNombre = infoGuardada?.grupo ?? gruposDeInstitucion.find((g) => String(g.id) === grupoId)?.nombre;

  return (
    <section className="max-w-5xl">
      <header className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <button type="button" onClick={volver} className="mb-2 flex items-center gap-1 text-sm text-blue-700 hover:underline">
            <ArrowLeft size={16} /> Volver a planeaciones
          </button>
          <h1 className="text-2xl font-semibold">{id ? "Editar planeación" : "Nueva planeación"}</h1>
          <p className="text-sm text-slate-500">{estadoGuardado}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {["docx", "pdf"].map((formato) => (
            <button
              key={formato}
              type="button"
              disabled={!id || guardando}
              title={id ? `Descargar en ${formato.toUpperCase()}` : "Guarde la planeación para descargarla"}
              onClick={async () => {
                try {
                  await descargar(`/planeaciones/${id}/exportar?formato=${formato}&plantilla=${plantilla}`, { nombrePorDefecto: `planeacion.${formato}` });
                } catch (err) {
                  setError(err.message);
                }
              }}
              className="flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm hover:bg-slate-50 disabled:opacity-50"
            >
              <Download size={16} /> {formato.toUpperCase()}
            </button>
          ))}
          {id && (
            <button
              type="button"
              onClick={() => setVista(vista === "documento" ? "editar" : "documento")}
              className="flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm hover:bg-slate-50"
            >
              <FileText size={16} /> Editar documento
            </button>
          )}
          <button
            type="button"
            onClick={() => setVista(vista === "editar" ? "previa" : "editar")}
            className="flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm hover:bg-slate-50"
          >
            {vista === "editar" ? <Eye size={16} /> : <Pencil size={16} />}
            {vista === "editar" ? "Vista previa" : "Editar"}
          </button>
          <button
            type="button"
            disabled={guardando}
            onClick={() => guardar()}
            className="flex items-center gap-2 rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            <Save size={16} /> Guardar borrador
          </button>
          {form.estado === "borrador" ? (
            <button
              type="button"
              disabled={guardando || !valido}
              onClick={() => cambiarEstado("terminada")}
              className="flex items-center gap-2 rounded-lg border border-emerald-600 px-3 py-2 text-sm text-emerald-700 hover:bg-emerald-50 disabled:opacity-50"
            >
              <CheckCircle2 size={16} /> Marcar terminada
            </button>
          ) : (
            <button
              type="button"
              disabled={guardando || !valido}
              onClick={() => cambiarEstado("borrador")}
              className="flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm hover:bg-slate-50 disabled:opacity-50"
            >
              <RotateCcw size={16} /> Volver a borrador
            </button>
          )}
        </div>
      </header>

      {plantillas.length > 0 && (
        <section className="mb-6">
          <h2 className="mb-2 text-sm font-semibold text-slate-700">Plantilla para descargar</h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {plantillas.map((p) => (
              <button
                key={p.clave}
                type="button"
                onClick={() => setPlantilla(p.clave)}
                aria-pressed={plantilla === p.clave}
                className={`overflow-hidden rounded-xl border-2 bg-white text-left hover:border-blue-400 ${
                  plantilla === p.clave ? "border-blue-600" : "border-slate-200"
                }`}
              >
                <div className="flex h-10">
                  <span className="flex-1" style={{ backgroundColor: `#${p.principal}` }} />
                  <span className="w-1/3" style={{ backgroundColor: `#${p.acento}` }} />
                </div>
                <div className="p-3">
                  <p className="font-semibold text-slate-900">{p.nombre}</p>
                  <p className="text-xs text-slate-600">{p.descripcion}</p>
                </div>
              </button>
            ))}
          </div>
        </section>
      )}

      {error && <p className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}

      {vista === "documento" && id ? (
        <EditorDocumento key={id} planeacionId={id} iaDisponible={iaDisponible} plantilla={plantillas.find((p) => p.clave === plantilla)} />
      ) : vista === "previa" ? (
        <VistaPrevia form={form} institucion={institucionNombre} grupo={grupoNombre} />
      ) : (
        <div className="space-y-5">
          <Seccion titulo="Datos generales">
            {id ? (
              <Campo etiqueta="Institución y grupo">
                <p className="rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700">
                  {institucionNombre} · {grupoNombre}
                </p>
              </Campo>
            ) : (
              <>
                <Campo etiqueta="Institución">
                  <select className={ENTRADA} value={institucionId} onChange={(e) => setInstitucionId(e.target.value)}>
                    {instituciones.map((i) => (
                      <option key={i.id} value={i.id}>{i.nombre}</option>
                    ))}
                  </select>
                </Campo>
                <Campo etiqueta="Grupo">
                  <select className={ENTRADA} value={grupoId} onChange={(e) => setGrupoId(e.target.value)} disabled={!gruposDeInstitucion.length}>
                    {gruposDeInstitucion.length === 0 && <option value="">Sin grupos en esta institución</option>}
                    {gruposDeInstitucion.map((g) => (
                      <option key={g.id} value={g.id}>{g.nombre}</option>
                    ))}
                  </select>
                </Campo>
              </>
            )}
            <Campo etiqueta="Asignatura">
              <input className={ENTRADA} maxLength={80} value={form.asignatura} onChange={(e) => cambiar("asignatura", e.target.value)} />
            </Campo>
            <Campo etiqueta="Título de la planeación">
              <input className={ENTRADA} maxLength={160} value={form.titulo} onChange={(e) => cambiar("titulo", e.target.value)} />
            </Campo>
            <Campo etiqueta="Temas (uno por línea)" className="md:col-span-2">
              <textarea className={ENTRADA} rows={3} value={form.temas} onChange={(e) => cambiar("temas", e.target.value)} />
            </Campo>
            <Campo etiqueta="Fecha de inicio">
              <input type="date" className={ENTRADA} value={form.fecha_inicio} onChange={(e) => cambiar("fecha_inicio", e.target.value)} />
            </Campo>
            <Campo etiqueta="Fecha de fin">
              <input type="date" className={ENTRADA} value={form.fecha_fin} onChange={(e) => cambiar("fecha_fin", e.target.value)} />
            </Campo>
            <Campo etiqueta="Duración (número de sesiones)">
              <input type="number" min={1} max={60} className={ENTRADA} value={form.duracion_sesiones} onChange={(e) => cambiar("duracion_sesiones", e.target.value)} />
            </Campo>
          </Seccion>

          <Seccion titulo="Propósito y aprendizajes">
            <Campo etiqueta="Propósito" extra={ia("proposito")} className="md:col-span-2">
              <textarea className={ENTRADA} rows={2} maxLength={4000} value={form.proposito} onChange={(e) => cambiar("proposito", e.target.value)} />
            </Campo>
            <Campo etiqueta="Objetivos" extra={ia("objetivos")} className="md:col-span-2">
              <textarea className={ENTRADA} rows={2} maxLength={4000} value={form.objetivos} onChange={(e) => cambiar("objetivos", e.target.value)} />
            </Campo>
            <Campo etiqueta="Aprendizajes esperados (uno por línea)" extra={ia("aprendizajes_esperados")}>
              <textarea className={ENTRADA} rows={4} value={form.aprendizajes_esperados} onChange={(e) => cambiar("aprendizajes_esperados", e.target.value)} />
            </Campo>
            <Campo etiqueta="Contenidos (uno por línea)" extra={ia("contenidos")}>
              <textarea className={ENTRADA} rows={4} value={form.contenidos} onChange={(e) => cambiar("contenidos", e.target.value)} />
            </Campo>
          </Seccion>

          <Seccion titulo="Actividades por momento">
            <Campo etiqueta="Inicio (una por línea)" extra={ia("actividades_inicio")}>
              <textarea className={ENTRADA} rows={4} value={form.actividades_inicio} onChange={(e) => cambiar("actividades_inicio", e.target.value)} />
            </Campo>
            <Campo etiqueta="Desarrollo (una por línea)" extra={ia("actividades_desarrollo")}>
              <textarea className={ENTRADA} rows={4} value={form.actividades_desarrollo} onChange={(e) => cambiar("actividades_desarrollo", e.target.value)} />
            </Campo>
            <Campo etiqueta="Cierre (una por línea)" extra={ia("actividades_cierre")} className="md:col-span-2">
              <textarea className={ENTRADA} rows={3} value={form.actividades_cierre} onChange={(e) => cambiar("actividades_cierre", e.target.value)} />
            </Campo>
          </Seccion>

          <Seccion titulo="Recursos y estrategias">
            <Campo etiqueta="Recursos didácticos (uno por línea)" extra={ia("recursos")}>
              <textarea className={ENTRADA} rows={3} value={form.recursos} onChange={(e) => cambiar("recursos", e.target.value)} />
            </Campo>
            <Campo etiqueta="Estrategias de enseñanza" extra={ia("estrategias")}>
              <textarea className={ENTRADA} rows={3} maxLength={4000} value={form.estrategias} onChange={(e) => cambiar("estrategias", e.target.value)} />
            </Campo>
          </Seccion>

          <Seccion titulo="Evaluación">
            <Campo etiqueta="Criterios de evaluación" extra={ia("criterios_evaluacion")}>
              <textarea className={ENTRADA} rows={3} maxLength={4000} value={form.criterios_evaluacion} onChange={(e) => cambiar("criterios_evaluacion", e.target.value)} />
            </Campo>
            <Campo etiqueta="Instrumentos (uno por línea)" extra={ia("instrumentos")}>
              <textarea className={ENTRADA} rows={3} value={form.instrumentos} onChange={(e) => cambiar("instrumentos", e.target.value)} />
            </Campo>
          </Seccion>

          <Seccion titulo="Observaciones y adecuaciones">
            <Campo etiqueta="Observaciones" extra={ia("observaciones")}>
              <textarea className={ENTRADA} rows={3} maxLength={4000} value={form.observaciones} onChange={(e) => cambiar("observaciones", e.target.value)} />
            </Campo>
            <Campo etiqueta="Adecuaciones" extra={ia("adecuaciones")}>
              <textarea className={ENTRADA} rows={3} maxLength={4000} value={form.adecuaciones} onChange={(e) => cambiar("adecuaciones", e.target.value)} />
            </Campo>
          </Seccion>
        </div>
      )}
    </section>
  );
}
