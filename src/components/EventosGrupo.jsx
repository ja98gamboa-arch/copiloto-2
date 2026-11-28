import { useEffect, useState } from "react";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { api } from "../api.js";

const TIPOS_ACTIVIDAD = [
  ["tarea", "Tarea"],
  ["proyecto", "Proyecto"],
  ["participacion", "Participación"],
  ["otra", "Otra"],
];

const CONFIG = {
  actividad: {
    titulo: "Actividades",
    singular: "actividad",
    ruta: "actividades",
    vacio: { nombre: "", tipo: "tarea", fecha: "", puntuacion_maxima: 10 },
    fechaEtiqueta: "Fecha límite",
    fechaCampo: "fecha_limite",
  },
  evaluacion: {
    titulo: "Evaluaciones",
    singular: "evaluación",
    ruta: "evaluaciones",
    vacio: { nombre: "", fecha: "", puntuacion_maxima: 10 },
    fechaEtiqueta: "Fecha de aplicación",
    fechaCampo: "fecha",
  },
};

const campo = "w-full rounded-lg border border-slate-300 px-3 py-2 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-200";

export default function EventosGrupo({ grupoId, tipo, onCambio }) {
  const config = CONFIG[tipo];
  const [lista, setLista] = useState([]);
  const [editando, setEditando] = useState(null); // null: cerrado | {}: nuevo | objeto: edición
  const [form, setForm] = useState(config.vacio);
  const [aviso, setAviso] = useState({ tipo: "", texto: "" });

  async function cargar() {
    try {
      setLista(await api(`/grupos/${grupoId}/${config.ruta}`));
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  useEffect(() => {
    setEditando(null);
    cargar();
  }, [grupoId, tipo]);

  function abrirNuevo() {
    setEditando({});
    setForm(config.vacio);
    setAviso({ tipo: "", texto: "" });
  }

  function abrirEdicion(item) {
    setEditando(item);
    setForm({
      nombre: item.nombre,
      tipo: item.tipo || "tarea",
      fecha: item[config.fechaCampo] || "",
      puntuacion_maxima: item.puntuacion_maxima,
    });
    setAviso({ tipo: "", texto: "" });
  }

  function cuerpo() {
    const base = { nombre: form.nombre.trim(), puntuacion_maxima: Number(form.puntuacion_maxima) };
    const fecha = form.fecha || null;
    return tipo === "actividad"
      ? { ...base, tipo: form.tipo, fecha_limite: fecha }
      : { ...base, fecha };
  }

  async function guardar(evento) {
    evento.preventDefault();
    try {
      if (editando.id) await api(`/${config.ruta}/${editando.id}`, { method: "PUT", body: cuerpo() });
      else await api(`/grupos/${grupoId}/${config.ruta}`, { method: "POST", body: cuerpo() });
      setEditando(null);
      setAviso({ tipo: "ok", texto: `${capital(config.singular)} guardada.` });
      await cargar();
      onCambio?.();
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  async function eliminar(item) {
    const aviso_calif = "Se borrarán también las calificaciones capturadas en ella.";
    if (!window.confirm(`¿Eliminar «${item.nombre}»? ${aviso_calif} Esta acción no se puede deshacer.`)) return;
    try {
      await api(`/${config.ruta}/${item.id}`, { method: "DELETE" });
      setAviso({ tipo: "ok", texto: `${capital(config.singular)} eliminada.` });
      await cargar();
      onCambio?.();
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          {tipo === "actividad"
            ? "Tareas, proyectos y participaciones con fecha límite opcional."
            : "Exámenes y evaluaciones con fecha de aplicación opcional."}
        </p>
        <button type="button" onClick={abrirNuevo} className="flex items-center gap-2 rounded-lg bg-blue-600 px-3 py-2 text-sm text-white hover:bg-blue-700">
          <Plus size={16} /> Nueva {config.singular}
        </button>
      </div>

      {aviso.texto && (
        <p className={`rounded-lg p-3 text-sm ${aviso.tipo === "ok" ? "bg-green-50 text-green-700" : "bg-red-50 text-red-700"}`}>{aviso.texto}</p>
      )}

      {editando && (
        <form onSubmit={guardar} className="grid gap-4 rounded-xl border border-blue-200 bg-white p-5 shadow-sm md:grid-cols-2">
          <label className="text-sm md:col-span-2">
            <span className="mb-1 block font-medium">Nombre</span>
            <input required maxLength={120} className={campo} value={form.nombre} onChange={(e) => setForm({ ...form, nombre: e.target.value })} />
          </label>
          {tipo === "actividad" && (
            <label className="text-sm">
              <span className="mb-1 block font-medium">Tipo</span>
              <select className={campo} value={form.tipo} onChange={(e) => setForm({ ...form, tipo: e.target.value })}>
                {TIPOS_ACTIVIDAD.map(([valor, texto]) => (
                  <option key={valor} value={valor}>{texto}</option>
                ))}
              </select>
            </label>
          )}
          <label className="text-sm">
            <span className="mb-1 block font-medium">{config.fechaEtiqueta} (opcional)</span>
            <input type="date" className={campo} value={form.fecha} onChange={(e) => setForm({ ...form, fecha: e.target.value })} />
          </label>
          <label className="text-sm">
            <span className="mb-1 block font-medium">Puntuación máxima</span>
            <input type="number" min={0.5} max={100} step="0.5" required className={campo} value={form.puntuacion_maxima} onChange={(e) => setForm({ ...form, puntuacion_maxima: e.target.value })} />
          </label>
          <div className="flex gap-3 md:col-span-2">
            <button type="submit" className="rounded-lg bg-blue-600 px-4 py-2 text-white hover:bg-blue-700">Guardar</button>
            <button type="button" onClick={() => setEditando(null)} className="rounded-lg border border-slate-300 px-4 py-2 hover:bg-slate-50">Cancelar</button>
          </div>
        </form>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        {lista.length === 0 ? (
          <p className="p-8 text-center text-sm text-slate-600">Aún no hay {config.titulo.toLowerCase()} en este grupo.</p>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="px-4 py-3 font-medium">Nombre</th>
                {tipo === "actividad" && <th className="px-4 py-3 font-medium">Tipo</th>}
                <th className="px-4 py-3 font-medium">{config.fechaEtiqueta}</th>
                <th className="px-4 py-3 font-medium">Máximo</th>
                <th className="px-4 py-3 text-right font-medium">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {lista.map((item) => (
                <tr key={item.id} className="border-t border-slate-100">
                  <td className="px-4 py-2.5 font-medium">{item.nombre}</td>
                  {tipo === "actividad" && (
                    <td className="px-4 py-2.5">{TIPOS_ACTIVIDAD.find(([v]) => v === item.tipo)?.[1] || item.tipo}</td>
                  )}
                  <td className="px-4 py-2.5">{item[config.fechaCampo] || "Sin fecha"}</td>
                  <td className="px-4 py-2.5">{item.puntuacion_maxima}</td>
                  <td className="px-4 py-2.5">
                    <div className="flex justify-end gap-1">
                      <button type="button" title="Editar" onClick={() => abrirEdicion(item)} className="rounded-md p-1.5 hover:bg-slate-100"><Pencil size={16} /></button>
                      <button type="button" title="Eliminar" onClick={() => eliminar(item)} className="rounded-md p-1.5 text-red-600 hover:bg-red-50"><Trash2 size={16} /></button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function capital(texto) {
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}
