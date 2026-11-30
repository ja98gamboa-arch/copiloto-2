import { useEffect, useState } from "react";
import { Trash2 } from "lucide-react";
import { api } from "../api.js";

const ESTADOS = [
  ["asistencia", "Asistencia", "bg-green-600 text-white"],
  ["falta", "Falta", "bg-red-600 text-white"],
  ["retardo", "Retardo", "bg-amber-500 text-white"],
  ["justificante", "Justificante", "bg-blue-600 text-white"],
];
const campo = "rounded-lg border border-slate-300 px-3 py-2 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-200";

// Fecha de hoy en la hora local del equipo, no en UTC.
function hoyLocal() {
  const d = new Date();
  const mes = String(d.getMonth() + 1).padStart(2, "0");
  const dia = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${mes}-${dia}`;
}

export default function AsistenciaGrupo({ grupoId, onCambio }) {
  const [sesiones, setSesiones] = useState([]);
  const [resumen, setResumen] = useState(null);
  const [fecha, setFecha] = useState(hoyLocal());
  const [sesion, setSesion] = useState(null); // pase de lista abierto
  const [cambios, setCambios] = useState({}); // alumno_id -> estado editado, sin guardar
  const [aviso, setAviso] = useState({ tipo: "", texto: "" });

  async function cargarTodo() {
    try {
      const [lista, datos] = await Promise.all([
        api(`/grupos/${grupoId}/sesiones`),
        api(`/grupos/${grupoId}/asistencia/resumen`),
      ]);
      setSesiones(lista);
      setResumen(datos);
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  useEffect(() => {
    setSesion(null);
    setCambios({});
    cargarTodo();
  }, [grupoId]);

  async function abrir(fechaElegida) {
    try {
      const detalle = await api(`/grupos/${grupoId}/sesiones`, { method: "POST", body: { fecha: fechaElegida } });
      setSesion(detalle);
      setCambios({});
      setAviso({ tipo: "", texto: "" });
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  function estadoDe(registro) {
    return cambios[registro.alumno_id] ?? registro.estado;
  }

  async function guardar() {
    const registros = sesion.registros.map((r) => ({ alumno_id: r.alumno_id, estado: estadoDe(r) }));
    try {
      const actualizada = await api(`/sesiones/${sesion.id}`, { method: "PUT", body: { registros } });
      setSesion(actualizada);
      setCambios({});
      setAviso({ tipo: "ok", texto: "Asistencia guardada." });
      await cargarTodo();
      onCambio?.();
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  async function eliminar() {
    if (!window.confirm(`¿Eliminar el pase de lista del ${sesion.fecha}? Se borrarán sus registros. Esta acción no se puede deshacer.`)) return;
    try {
      await api(`/sesiones/${sesion.id}`, { method: "DELETE" });
      setSesion(null);
      setCambios({});
      setAviso({ tipo: "ok", texto: "Pase de lista eliminado." });
      await cargarTodo();
      onCambio?.();
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  async function cambiarSuspension(suspendida) {
    try {
      const actualizada = await api(`/sesiones/${sesion.id}/suspension`, { method: "PUT", body: { suspendida } });
      setSesion(actualizada);
      setCambios({});
      setAviso({
        tipo: "ok",
        texto: suspendida ? "Clase marcada como suspendida. La dosificación se recalculó." : "Suspensión quitada.",
      });
      await cargarTodo();
      onCambio?.();
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  const hayCambios = Object.keys(cambios).length > 0;

  return (
    <div className="space-y-6">
      <p className="text-sm text-slate-600">
        Pase de lista por clase. Cada alumno puede quedar como asistencia, falta, retardo o justificante. Si no se marca nada, se cuenta como asistencia.
      </p>

      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-sm text-slate-700">
          Fecha de la clase
          <input type="date" value={fecha} onChange={(e) => setFecha(e.target.value)} className={campo} />
        </label>
        <button
          type="button"
          onClick={() => fecha && abrir(fecha)}
          disabled={!fecha}
          className="rounded-lg bg-blue-600 px-3 py-2 text-sm text-white hover:bg-blue-700 disabled:opacity-50"
        >
          Abrir pase de lista
        </button>
      </div>

      {aviso.texto && (
        <p className={`rounded-lg p-3 text-sm ${aviso.tipo === "ok" ? "bg-green-50 text-green-700" : "bg-red-50 text-red-700"}`}>{aviso.texto}</p>
      )}

      {sesion && (
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-semibold">Pase de lista del {sesion.fecha}</h2>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => cambiarSuspension(!sesion.suspendida)}
                className="rounded-lg border border-amber-300 px-3 py-1.5 text-sm text-amber-800 hover:bg-amber-50"
              >
                {sesion.suspendida ? "Quitar suspensión" : "Marcar clase suspendida"}
              </button>
            </div>
            <button type="button" onClick={eliminar} className="flex items-center gap-2 rounded-lg border border-red-300 px-3 py-1.5 text-sm text-red-700 hover:bg-red-50">
              <Trash2 size={14} /> Eliminar pase
            </button>
          </div>

          {sesion.suspendida ? (
            <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">
              Clase suspendida: no se pasa lista y no cuenta en la asistencia. Cuenta como día perdido en la dosificación.
            </p>
          ) : sesion.registros.length === 0 ? (
            <p className="text-sm text-slate-600">Este grupo no tiene alumnos activos. Agregue alumnos en la sección Alumnos.</p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {sesion.registros.map((r) => {
                const actual = estadoDe(r);
                return (
                  <li key={r.alumno_id} className="flex flex-wrap items-center justify-between gap-3 py-2">
                    <span className="text-sm font-medium">{r.apellidos}, {r.nombre}</span>
                    <div className="flex flex-wrap gap-1" role="group" aria-label={`Asistencia de ${r.nombre}`}>
                      {ESTADOS.map(([valor, texto, color]) => (
                        <button
                          key={valor}
                          type="button"
                          aria-pressed={actual === valor}
                          onClick={() => setCambios((prev) => ({ ...prev, [r.alumno_id]: valor }))}
                          className={`rounded-lg px-2.5 py-1 text-xs transition ${
                            actual === valor ? color : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                          }`}
                        >
                          {texto}
                        </button>
                      ))}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}

          {!sesion.suspendida && sesion.registros.length > 0 && (
            <div className="flex items-center justify-end gap-3">
              {hayCambios && <span className="text-sm text-amber-700">Hay cambios sin guardar.</span>}
              <button
                type="button"
                onClick={guardar}
                className="rounded-lg bg-blue-600 px-4 py-2 text-sm text-white hover:bg-blue-700"
              >
                Guardar asistencia
              </button>
            </div>
          )}
        </div>
      )}

      <div>
        <h2 className="mb-3 font-semibold">Clases registradas</h2>
        {sesiones.length === 0 ? (
          <p className="text-sm text-slate-600">Todavía no hay pases de lista en este grupo.</p>
        ) : (
          <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
            {sesiones.map((s) => (
              <li key={s.id}>
                <button
                  type="button"
                  onClick={() => abrir(s.fecha)}
                  className="flex w-full flex-wrap items-center justify-between gap-2 px-4 py-3 text-left text-sm hover:bg-slate-50"
                >
                  <span className="font-medium">{s.fecha}</span>
                  <span className="text-slate-600">
                    Faltas: {s.conteo.falta} · Retardos: {s.conteo.retardo} · Justificantes: {s.conteo.justificante}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      {resumen && resumen.alumnos.length > 0 && (
        <div>
          <h2 className="mb-1 font-semibold">Resumen por alumno</h2>
          <p className="mb-3 text-sm text-slate-600">Sesiones registradas: {resumen.sesiones}</p>
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-left text-slate-600">
                <tr>
                  <th className="px-4 py-2">Alumno</th>
                  {ESTADOS.map(([valor, texto]) => (
                    <th key={valor} className="px-4 py-2 text-right">{texto}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {resumen.alumnos.map((fila) => (
                  <tr key={fila.alumno_id} className="border-t border-slate-100">
                    <td className="px-4 py-2">{fila.apellidos}, {fila.nombre}</td>
                    {ESTADOS.map(([valor]) => (
                      <td key={valor} className="px-4 py-2 text-right">{fila[valor]}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
