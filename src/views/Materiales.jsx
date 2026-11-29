import { useEffect, useState } from "react";
import { FolderOpen, Search, Sparkles, Trash2, Upload } from "lucide-react";
import { BASE } from "../config.js";
import { api, getToken } from "../api.js";

const BOTON = "inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-sm disabled:opacity-50";

function tamano(bytes) {
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

export default function Materiales() {
  const [grupos, setGrupos] = useState([]);
  const [grupoId, setGrupoId] = useState("");
  const [materiales, setMateriales] = useState([]);
  const [filtroAsignatura, setFiltroAsignatura] = useState("");
  const [asignatura, setAsignatura] = useState("");
  const [nombre, setNombre] = useState("");
  const [archivo, setArchivo] = useState(null);
  const [claveArchivo, setClaveArchivo] = useState(0);
  const [subiendo, setSubiendo] = useState(false);
  const [error, setError] = useState("");
  const [aviso, setAviso] = useState("");
  const [abierto, setAbierto] = useState(null);
  const [propuesta, setPropuesta] = useState(null);
  const [pensando, setPensando] = useState(null);
  const [termino, setTermino] = useState("");
  const [resultadosBusqueda, setResultadosBusqueda] = useState(null);
  const [buscando, setBuscando] = useState(false);

  useEffect(() => {
    api("/grupos")
      .then((lista) => {
        setGrupos(lista);
        if (lista.length) setGrupoId(String(lista[0].id));
      })
      .catch((err) => setError(err.message));
  }, []);

  function cargar() {
    if (!grupoId) return;
    api(`/materiales?group_id=${grupoId}`)
      .then(setMateriales)
      .catch((err) => setError(err.message));
  }

  useEffect(() => {
    setAbierto(null);
    setPropuesta(null);
    setFiltroAsignatura("");
    cargar();
  }, [grupoId]);

  const asignaturas = [...new Set(materiales.map((m) => m.asignatura))].sort();
  const visibles = filtroAsignatura ? materiales.filter((m) => m.asignatura === filtroAsignatura) : materiales;

  async function buscarEnTextos(evento) {
    evento.preventDefault();
    const q = termino.trim();
    if (q.length < 2) {
      setError("Escriba al menos 2 caracteres para buscar.");
      return;
    }
    setBuscando(true);
    setError("");
    try {
      setResultadosBusqueda(await api(`/materiales/buscar?q=${encodeURIComponent(q)}`));
    } catch (err) {
      setError(err.message);
    } finally {
      setBuscando(false);
    }
  }

  async function subir(evento) {
    evento.preventDefault();
    if (!archivo || !asignatura.trim() || !grupoId) return;
    setSubiendo(true);
    setError("");
    setAviso("");
    const datos = new FormData();
    datos.append("group_id", grupoId);
    datos.append("asignatura", asignatura.trim());
    datos.append("nombre", nombre.trim());
    datos.append("archivo", archivo);
    const cabeceras = {};
    const token = getToken();
    if (token) cabeceras.Authorization = `Bearer ${token}`;
    try {
      const r = await fetch(`${BASE}/materiales`, { method: "POST", headers: cabeceras, body: datos });
      const cuerpo = await r.json().catch(() => null);
      if (!r.ok) throw new Error(typeof cuerpo?.detail === "string" ? cuerpo.detail : `Error del servicio (${r.status})`);
      setAviso(`Material "${cuerpo.nombre}" guardado.`);
      setArchivo(null);
      setNombre("");
      setClaveArchivo((k) => k + 1);
      cargar();
    } catch (err) {
      setError(err instanceof TypeError ? "No hay conexión con el servicio local." : err.message);
    } finally {
      setSubiendo(false);
    }
  }

  async function verTexto(id) {
    setError("");
    try {
      setAbierto(await api(`/materiales/${id}`));
    } catch (err) {
      setError(err.message);
    }
  }

  async function proponer(id) {
    setPensando(id);
    setError("");
    setPropuesta(null);
    try {
      setPropuesta({ id, ...(await api(`/materiales/${id}/propuesta`, { method: "POST" })) });
    } catch (err) {
      setError(err.message);
    } finally {
      setPensando(null);
    }
  }

  async function eliminar(material) {
    if (!window.confirm(`¿Eliminar "${material.nombre}"? Se borran el archivo y su texto.`)) return;
    setError("");
    try {
      await api(`/materiales/${material.id}`, { method: "DELETE" });
      if (abierto?.id === material.id) setAbierto(null);
      if (propuesta?.id === material.id) setPropuesta(null);
      cargar();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section className="max-w-5xl space-y-5">
      <header>
        <h1 className="text-2xl font-semibold">Materiales de clase</h1>
        <p className="text-slate-600">
          Suba los materiales que usa en clase en PDF, Word o TXT. Solo usted los ve. La IA, si está configurada, puede proponer temas y contenidos que usted revisa antes de usarlos.
        </p>
      </header>

      {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {aviso && <p className="rounded-lg bg-green-50 px-3 py-2 text-sm text-green-800">{aviso}</p>}

      {grupos.length === 0 ? (
        <p className="rounded-xl border border-dashed border-slate-300 p-6 text-sm text-slate-600">
          Primero registre un grupo en el módulo Grupos.
        </p>
      ) : (
        <>
          <form onSubmit={subir} className="grid gap-3 rounded-xl border border-slate-200 bg-white p-5 md:grid-cols-2">
            <label className="text-sm">
              <span className="mb-1 block text-slate-600">Grupo</span>
              <select className="w-full rounded-lg border border-slate-300 px-3 py-2" value={grupoId} onChange={(e) => setGrupoId(e.target.value)}>
                {grupos.map((g) => (
                  <option key={g.id} value={g.id}>{g.nombre}</option>
                ))}
              </select>
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-slate-600">Asignatura</span>
              <input className="w-full rounded-lg border border-slate-300 px-3 py-2" list="asignaturas" maxLength={80} value={asignatura} onChange={(e) => setAsignatura(e.target.value)} />
              <datalist id="asignaturas">
                {asignaturas.map((a) => <option key={a} value={a} />)}
              </datalist>
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-slate-600">Nombre (opcional)</span>
              <input className="w-full rounded-lg border border-slate-300 px-3 py-2" maxLength={120} value={nombre} onChange={(e) => setNombre(e.target.value)} />
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-slate-600">Archivo (PDF, DOCX o TXT, máximo 10 MB)</span>
              <input key={claveArchivo} type="file" accept=".pdf,.docx,.txt" className="w-full text-sm" onChange={(e) => setArchivo(e.target.files[0] || null)} />
            </label>
            <div className="md:col-span-2">
              <button type="submit" disabled={subiendo || !archivo || !asignatura.trim()} className={`${BOTON} border-blue-600 bg-blue-600 text-white`}>
                <Upload size={16} /> {subiendo ? "Subiendo..." : "Subir material"}
              </button>
            </div>
          </form>

          <form onSubmit={buscarEnTextos} className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white p-4">
            <Search size={16} className="text-slate-400" />
            <input
              className="min-w-[200px] flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
              placeholder="Buscar un tema o palabra dentro de sus PDF, Word y TXT (todos sus grupos)"
              maxLength={120}
              value={termino}
              onChange={(e) => setTermino(e.target.value)}
            />
            <button type="submit" disabled={buscando} className={`${BOTON} border-slate-300 bg-white`}>
              {buscando ? "Buscando..." : "Buscar"}
            </button>
            {resultadosBusqueda && (
              <button type="button" className="text-sm text-slate-500 hover:underline" onClick={() => { setResultadosBusqueda(null); setTermino(""); }}>
                Limpiar
              </button>
            )}
          </form>

          {resultadosBusqueda && (
            <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-sm text-slate-600">
                {resultadosBusqueda.length === 0 ? "No encontramos ese texto en sus materiales." : `Encontrado en ${resultadosBusqueda.length} material(es):`}
              </p>
              {resultadosBusqueda.map((r) => (
                <div key={r.id} className="border-t border-slate-100 pt-3 first:border-0 first:pt-0">
                  <p className="font-medium">
                    {r.nombre} <span className="text-xs font-normal text-slate-500">· {r.asignatura}</span>
                  </p>
                  <ul className="mt-1 space-y-1 text-sm text-slate-700">
                    {r.fragmentos.map((f, i) => (
                      <li key={i}>“{f}”</li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-lg font-semibold">Materiales del grupo</h2>
            {asignaturas.length > 1 && (
              <select className="rounded-lg border border-slate-300 px-3 py-2 text-sm" value={filtroAsignatura} onChange={(e) => setFiltroAsignatura(e.target.value)}>
                <option value="">Todas las asignaturas</option>
                {asignaturas.map((a) => <option key={a} value={a}>{a}</option>)}
              </select>
            )}
          </div>

          {visibles.length === 0 ? (
            <p className="text-sm text-slate-500">Todavía no hay materiales en este grupo.</p>
          ) : (
            <ul className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white">
              {visibles.map((m) => (
                <li key={m.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
                  <div className="min-w-0">
                    <p className="flex items-center gap-2 font-medium"><FolderOpen size={16} className="text-slate-400" /> {m.nombre}</p>
                    <p className="text-xs text-slate-500">
                      {m.asignatura} · {m.tipo.toUpperCase()} · {tamano(m.tamano)} · {m.caracteres.toLocaleString("es-MX")} caracteres
                      {m.truncado && " · se guardó solo el inicio por su longitud"}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button type="button" className={`${BOTON} border-slate-300 bg-white`} onClick={() => verTexto(m.id)}>Ver texto</button>
                    <button type="button" className={`${BOTON} border-slate-300 bg-white`} disabled={pensando === m.id} onClick={() => proponer(m.id)}>
                      <Sparkles size={16} /> {pensando === m.id ? "Consultando IA..." : "Proponer temas"}
                    </button>
                    <button type="button" aria-label={`Eliminar ${m.nombre}`} className={`${BOTON} border-red-300 bg-white text-red-700`} onClick={() => eliminar(m)}>
                      <Trash2 size={16} />
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}

          {abierto && (
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="font-semibold">Texto de {abierto.nombre}</h3>
                <button type="button" className="text-sm text-slate-500 hover:underline" onClick={() => setAbierto(null)}>Cerrar</button>
              </div>
              <pre className="max-h-96 overflow-auto whitespace-pre-wrap text-sm text-slate-800">{abierto.texto}</pre>
            </div>
          )}

          {propuesta && (
            <div className="rounded-xl border border-blue-200 bg-blue-50 p-5">
              <p className="mb-3 text-sm text-slate-700">{propuesta.aviso}</p>
              <div className="grid gap-5 md:grid-cols-2">
                <div>
                  <h3 className="mb-2 font-semibold">Temas propuestos</h3>
                  {propuesta.temas.length ? <ul className="list-disc space-y-1 pl-5 text-sm">{propuesta.temas.map((t) => <li key={t}>{t}</li>)}</ul> : <p className="text-sm text-slate-500">Sin propuestas.</p>}
                </div>
                <div>
                  <h3 className="mb-2 font-semibold">Contenidos propuestos</h3>
                  {propuesta.contenidos.length ? <ul className="list-disc space-y-1 pl-5 text-sm">{propuesta.contenidos.map((c) => <li key={c}>{c}</li>)}</ul> : <p className="text-sm text-slate-500">Sin propuestas.</p>}
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}