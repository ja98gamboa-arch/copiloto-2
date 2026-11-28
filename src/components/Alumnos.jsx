import { useEffect, useMemo, useState } from "react";
import { Download, Pencil, Plus, Search, Trash2, UserMinus, UserPlus, Upload } from "lucide-react";
import { api, getToken } from "../api.js";
import ImportarAlumnos from "./ImportarAlumnos.jsx";

import { BASE } from "../config.js";
const VACIO = { nombre: "", apellidos: "", matricula: "" };
const campo = "w-full rounded-lg border border-slate-300 px-3 py-2 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-200";

function normalizar(texto) {
  return texto.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

async function descargarPlantilla(formato) {
  const respuesta = await fetch(`${BASE}/alumnos/plantilla/${formato}`, {
    headers: { Authorization: `Bearer ${getToken()}` },
  });
  if (!respuesta.ok) throw new Error("No se pudo descargar la plantilla.");
  const url = URL.createObjectURL(await respuesta.blob());
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = `plantilla_alumnos.${formato}`;
  enlace.click();
  URL.revokeObjectURL(url);
}

export default function Alumnos({ grupoId, onCambio }) {
  const [alumnos, setAlumnos] = useState([]);
  const [busqueda, setBusqueda] = useState("");
  const [editando, setEditando] = useState(null); // null: cerrado | {}: nuevo | alumno: edición
  const [form, setForm] = useState(VACIO);
  const [importando, setImportando] = useState(false);
  const [aviso, setAviso] = useState({ tipo: "", texto: "" });

  async function cargar() {
    try {
      setAlumnos(await api(`/grupos/${grupoId}/alumnos`));
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  useEffect(() => {
    cargar();
  }, [grupoId]);

  const visibles = useMemo(() => {
    const termino = normalizar(busqueda.trim());
    return alumnos.filter((a) => normalizar(`${a.apellidos} ${a.nombre} ${a.matricula}`).includes(termino));
  }, [alumnos, busqueda]);

  function abrirNuevo() {
    setEditando({});
    setForm(VACIO);
    setAviso({ tipo: "", texto: "" });
  }

  function abrirEdicion(alumno) {
    setEditando(alumno);
    setForm({ nombre: alumno.nombre, apellidos: alumno.apellidos, matricula: alumno.matricula });
    setAviso({ tipo: "", texto: "" });
  }

  async function guardar(evento) {
    evento.preventDefault();
    const cuerpo = { nombre: form.nombre.trim(), apellidos: form.apellidos.trim(), matricula: form.matricula.trim(), activo: editando.activo ?? true };
    try {
      if (editando.id) await api(`/alumnos/${editando.id}`, { method: "PUT", body: cuerpo });
      else await api(`/grupos/${grupoId}/alumnos`, { method: "POST", body: cuerpo });
      setEditando(null);
      setAviso({ tipo: "ok", texto: "Alumno guardado." });
      await cargar();
      onCambio?.();
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  async function cambiarEstado(alumno) {
    try {
      await api(`/alumnos/${alumno.id}`, {
        method: "PUT",
        body: { nombre: alumno.nombre, apellidos: alumno.apellidos, matricula: alumno.matricula, activo: !alumno.activo },
      });
      setAviso({ tipo: "ok", texto: alumno.activo ? "Alumno dado de baja. Su historial se conserva." : "Alumno reactivado." });
      await cargar();
      onCambio?.();
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  async function eliminar(alumno) {
    if (!window.confirm(`¿Eliminar a ${alumno.nombre} ${alumno.apellidos}? Esta acción no se puede deshacer.`)) return;
    try {
      await api(`/alumnos/${alumno.id}`, { method: "DELETE" });
      setAviso({ tipo: "ok", texto: "Alumno eliminado." });
      await cargar();
      onCambio?.();
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  if (importando) {
    return (
      <ImportarAlumnos
        grupoId={grupoId}
        onCancelar={() => setImportando(false)}
        onTerminado={async () => {
          setImportando(false);
          await cargar();
          onCambio?.();
        }}
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative min-w-[220px] flex-1">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
          <input className={`${campo} pl-9`} placeholder="Buscar por nombre o matrícula" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} />
        </div>
        <button type="button" onClick={abrirNuevo} className="flex items-center gap-2 rounded-lg bg-blue-600 px-3 py-2 text-sm text-white hover:bg-blue-700">
          <Plus size={16} /> Nuevo alumno
        </button>
        <button type="button" onClick={() => setImportando(true)} className="flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm hover:bg-slate-50">
          <Upload size={16} /> Importar lista
        </button>
        <button type="button" onClick={() => descargarPlantilla("xlsx").catch((e) => setAviso({ tipo: "error", texto: e.message }))} className="flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm hover:bg-slate-50">
          <Download size={16} /> Plantilla .xlsx
        </button>
        <button type="button" onClick={() => descargarPlantilla("csv").catch((e) => setAviso({ tipo: "error", texto: e.message }))} className="flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm hover:bg-slate-50">
          <Download size={16} /> Plantilla .csv
        </button>
      </div>

      {aviso.texto && (
        <p className={`rounded-lg p-3 text-sm ${aviso.tipo === "ok" ? "bg-green-50 text-green-700" : "bg-red-50 text-red-700"}`}>{aviso.texto}</p>
      )}

      {editando && (
        <form onSubmit={guardar} className="grid gap-4 rounded-xl border border-blue-200 bg-white p-5 shadow-sm md:grid-cols-3">
          <label className="text-sm">
            <span className="mb-1 block font-medium">Nombre(s)</span>
            <input required maxLength={80} className={campo} value={form.nombre} onChange={(e) => setForm({ ...form, nombre: e.target.value })} />
          </label>
          <label className="text-sm">
            <span className="mb-1 block font-medium">Apellidos</span>
            <input required maxLength={80} className={campo} value={form.apellidos} onChange={(e) => setForm({ ...form, apellidos: e.target.value })} />
          </label>
          <label className="text-sm">
            <span className="mb-1 block font-medium">Matrícula (opcional)</span>
            <input maxLength={30} className={campo} value={form.matricula} onChange={(e) => setForm({ ...form, matricula: e.target.value })} />
          </label>
          <div className="flex gap-3 md:col-span-3">
            <button type="submit" className="rounded-lg bg-blue-600 px-4 py-2 text-white hover:bg-blue-700">Guardar alumno</button>
            <button type="button" onClick={() => setEditando(null)} className="rounded-lg border border-slate-300 px-4 py-2 hover:bg-slate-50">Cancelar</button>
          </div>
        </form>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        {alumnos.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-600">
            <p className="font-medium">Este grupo aún no tiene alumnos.</p>
            <p className="mt-1">Agregue uno con "Nuevo alumno" o importe una lista con "Importar lista".</p>
          </div>
        ) : visibles.length === 0 ? (
          <p className="p-6 text-center text-sm text-slate-600">Ningún alumno coincide con la búsqueda.</p>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="px-4 py-3 font-medium">Apellidos</th>
                <th className="px-4 py-3 font-medium">Nombre(s)</th>
                <th className="px-4 py-3 font-medium">Matrícula</th>
                <th className="px-4 py-3 font-medium">Estado</th>
                <th className="px-4 py-3 text-right font-medium">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {visibles.map((a) => (
                <tr key={a.id} className={`border-t border-slate-100 ${a.activo ? "" : "text-slate-500"}`}>
                  <td className="px-4 py-2.5">{a.apellidos}</td>
                  <td className="px-4 py-2.5">{a.nombre}</td>
                  <td className="px-4 py-2.5">{a.matricula || "—"}</td>
                  <td className="px-4 py-2.5">
                    <span className={`rounded-full px-2 py-0.5 text-xs ${a.activo ? "bg-green-50 text-green-700" : "bg-slate-100 text-slate-600"}`}>
                      {a.activo ? "Activo" : "Baja"}
                    </span>
                  </td>
                  <td className="px-4 py-2.5">
                    <div className="flex justify-end gap-1">
                      <button type="button" title="Editar" onClick={() => abrirEdicion(a)} className="rounded-md p-1.5 hover:bg-slate-100"><Pencil size={16} /></button>
                      <button type="button" title={a.activo ? "Dar de baja" : "Reactivar"} onClick={() => cambiarEstado(a)} className="rounded-md p-1.5 hover:bg-slate-100">
                        {a.activo ? <UserMinus size={16} /> : <UserPlus size={16} />}
                      </button>
                      <button type="button" title="Eliminar" onClick={() => eliminar(a)} className="rounded-md p-1.5 text-red-600 hover:bg-red-50"><Trash2 size={16} /></button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      <p className="text-xs text-slate-500">
        {alumnos.filter((a) => a.activo).length} activos · {alumnos.filter((a) => !a.activo).length} dados de baja
      </p>
    </div>
  );
}
