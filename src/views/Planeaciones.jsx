import { useEffect, useState } from "react";
import { BookOpen, Copy, Pencil, Plus, Trash2 } from "lucide-react";
import { api } from "../api.js";
import EditorPlaneacion from "../components/EditorPlaneacion.jsx";

const FILTRO_VACIO = { institucion: "", grupo: "", asignatura: "", estado: "" };

function fechaCorta(iso) {
  if (!iso) return "Sin fecha";
  return new Date(`${iso}T00:00:00`).toLocaleDateString("es-MX", { day: "numeric", month: "short", year: "numeric" });
}

export default function Planeaciones() {
  const [instituciones, setInstituciones] = useState([]);
  const [grupos, setGrupos] = useState([]);
  const [planeaciones, setPlaneaciones] = useState([]);
  const [filtros, setFiltros] = useState(FILTRO_VACIO);
  const [seleccionada, setSeleccionada] = useState(null);
  const [confirmandoBorrar, setConfirmandoBorrar] = useState(null);
  const [editando, setEditando] = useState(null); // { id } para editar, { nueva: true } para crear
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api("/instituciones/espacios"), api("/grupos")])
      .then(([inst, grp]) => {
        setInstituciones(inst);
        setGrupos(grp);
      })
      .catch((err) => setError(err.message));
  }, []);

  async function cargar() {
    setCargando(true);
    const params = new URLSearchParams();
    if (filtros.grupo) params.set("grupo_id", filtros.grupo);
    if (filtros.asignatura.trim()) params.set("asignatura", filtros.asignatura.trim());
    if (filtros.estado) params.set("estado", filtros.estado);
    try {
      setPlaneaciones(await api(`/planeaciones?${params}`));
      setError("");
    } catch (err) {
      setError(err.message);
    } finally {
      setCargando(false);
    }
  }

  useEffect(() => {
    cargar();
  }, [filtros.grupo, filtros.asignatura, filtros.estado]);

  function cambiarFiltro(campo, valor) {
    setFiltros((f) => {
      const nuevo = { ...f, [campo]: valor };
      if (campo === "institucion") {
        const grupoValido = grupos.some((g) => String(g.id) === nuevo.grupo && String(g.institucion_id) === valor);
        if (!grupoValido) nuevo.grupo = "";
      }
      return nuevo;
    });
  }

  async function duplicar(id) {
    try {
      const copia = await api(`/planeaciones/${id}/duplicar`, { method: "POST" });
      setSeleccionada(copia.id);
      cargar();
    } catch (err) {
      setError(err.message);
    }
  }

  async function eliminar(id) {
    try {
      await api(`/planeaciones/${id}`, { method: "DELETE" });
      setConfirmandoBorrar(null);
      if (seleccionada === id) setSeleccionada(null);
      cargar();
    } catch (err) {
      setError(err.message);
    }
  }

  if (editando) {
    return (
      <EditorPlaneacion
        key={editando.id ?? "nueva"}
        planeacionId={editando.id ?? null}
        instituciones={instituciones}
        grupos={grupos}
        onVolver={() => {
          setEditando(null);
          cargar();
        }}
      />
    );
  }

  const gruposFiltro = filtros.institucion
    ? grupos.filter((g) => String(g.institucion_id) === filtros.institucion)
    : grupos;
  const visibles = planeaciones.filter(
    (p) => !filtros.institucion || String(p.institucion_id) === filtros.institucion,
  );
  const sinGrupos = !cargando && grupos.length === 0;

  return (
    <section className="max-w-5xl">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Planeaciones</h1>
          <p className="text-slate-600">Planeaciones didácticas por institución, grupo y asignatura.</p>
        </div>
        <button
          type="button"
          disabled={sinGrupos}
          onClick={() => setEditando({ nueva: true })}
          className="flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          <Plus size={16} /> Nueva planeación
        </button>
      </header>

      {sinGrupos && (
        <p className="mb-4 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
          Para crear una planeación primero registre un grupo en la sección Grupos.
        </p>
      )}
      {error && <p className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}

      <div className="mb-6 grid gap-3 rounded-xl border border-slate-200 bg-white p-4 md:grid-cols-4">
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-slate-700">Institución</span>
          <select
            className="w-full rounded-lg border border-slate-300 px-3 py-2"
            value={filtros.institucion}
            onChange={(e) => cambiarFiltro("institucion", e.target.value)}
          >
            <option value="">Todas</option>
            {instituciones.map((i) => (
              <option key={i.id} value={i.id}>{i.nombre}</option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-slate-700">Grupo</span>
          <select
            className="w-full rounded-lg border border-slate-300 px-3 py-2"
            value={filtros.grupo}
            onChange={(e) => cambiarFiltro("grupo", e.target.value)}
          >
            <option value="">Todos</option>
            {gruposFiltro.map((g) => (
              <option key={g.id} value={g.id}>{g.nombre} · {g.institucion_nombre}</option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-slate-700">Asignatura</span>
          <input
            className="w-full rounded-lg border border-slate-300 px-3 py-2"
            placeholder="Buscar asignatura"
            value={filtros.asignatura}
            onChange={(e) => cambiarFiltro("asignatura", e.target.value)}
          />
        </label>
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-slate-700">Estado</span>
          <select
            className="w-full rounded-lg border border-slate-300 px-3 py-2"
            value={filtros.estado}
            onChange={(e) => cambiarFiltro("estado", e.target.value)}
          >
            <option value="">Todos</option>
            <option value="borrador">Borradores</option>
            <option value="terminada">Terminadas</option>
          </select>
        </label>
      </div>

      {cargando ? (
        <p className="text-slate-500">Cargando planeaciones...</p>
      ) : visibles.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-slate-500">
          <BookOpen className="mx-auto mb-2 text-slate-400" size={28} />
          No hay planeaciones con estos filtros.
        </div>
      ) : (
        <ul className="space-y-3">
          {visibles.map((p) => {
            const activa = seleccionada === p.id;
            return (
              <li
                key={p.id}
                onClick={() => setSeleccionada(p.id)}
                className={`cursor-pointer rounded-xl border bg-white p-4 transition ${
                  activa ? "border-blue-500 ring-1 ring-blue-500" : "border-slate-200 hover:border-slate-300"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h2 className="truncate font-semibold text-slate-900">{p.titulo}</h2>
                    <p className="text-sm text-slate-600">
                      {p.asignatura} · {p.grupo_nombre} · {p.institucion_nombre}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">
                      {fechaCorta(p.fecha_inicio)} – {fechaCorta(p.fecha_fin)} ·{" "}
                      {p.estado === "terminada" ? "Terminada" : "Borrador"}
                    </p>
                  </div>
                  <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
                    <button
                      type="button"
                      onClick={() => setEditando({ id: p.id })}
                      className="flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50"
                    >
                      <Pencil size={14} /> Editar
                    </button>
                    <button
                      type="button"
                      onClick={() => duplicar(p.id)}
                      className="flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50"
                    >
                      <Copy size={14} /> Duplicar
                    </button>
                    {confirmandoBorrar === p.id ? (
                      <button
                        type="button"
                        onClick={() => eliminar(p.id)}
                        className="rounded-lg bg-red-600 px-3 py-1.5 text-sm text-white hover:bg-red-700"
                      >
                        Confirmar eliminación
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setConfirmandoBorrar(p.id)}
                        className="flex items-center gap-1 rounded-lg border border-red-300 px-3 py-1.5 text-sm text-red-700 hover:bg-red-50"
                      >
                        <Trash2 size={14} /> Eliminar
                      </button>
                    )}
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
