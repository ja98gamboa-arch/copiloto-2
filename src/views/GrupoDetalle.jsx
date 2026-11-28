import { useEffect, useState } from "react";
import { ArrowLeft, Trash2 } from "lucide-react";
import { api } from "../api.js";
import FormGrupo, { NIVELES } from "../components/FormGrupo.jsx";
import Alumnos from "../components/Alumnos.jsx";
import EventosGrupo from "../components/EventosGrupo.jsx";
import CalificacionesGrupo from "../components/CalificacionesGrupo.jsx";
import HistorialAlumnos from "../components/HistorialAlumnos.jsx";

// Las secciones sin fase todavía no tienen funciones. Se muestran como "próximamente",
// sin botones, para no presentar datos ni acciones que no existan.
export const SECCIONES = [
  { id: "info", nombre: "Información general" },
  { id: "alumnos", nombre: "Alumnos" },
  { id: "actividades", nombre: "Actividades" },
  { id: "evaluaciones", nombre: "Evaluaciones" },
  { id: "calificaciones", nombre: "Calificaciones" },
  { id: "historial", nombre: "Historial académico" },
  { id: "asistencia", nombre: "Asistencia", fase: 6, descripcion: "registro de asistencia por clase" },
];

export default function GrupoDetalle({ grupoId, onVolver }) {
  const [detalle, setDetalle] = useState(null);
  const [seccion, setSeccion] = useState("info");
  const [error, setError] = useState("");
  const [aviso, setAviso] = useState("");

  function recargarDetalle() {
    api(`/grupos/${grupoId}`)
      .then(setDetalle)
      .catch((err) => setError(err.message));
  }

  useEffect(() => {
    recargarDetalle();
  }, [grupoId]);

  async function eliminar() {
    if (!window.confirm(`¿Eliminar el grupo ${detalle.nombre}? Se borrarán sus alumnos, actividades y evaluaciones. Esta acción no se puede deshacer.`)) return;
    try {
      await api(`/grupos/${grupoId}`, { method: "DELETE" });
      onVolver();
    } catch (err) {
      setError(err.message);
    }
  }

  if (error && !detalle) {
    return (
      <section>
        <button type="button" onClick={onVolver} className="mb-4 flex items-center gap-2 text-sm text-blue-700 hover:underline">
          <ArrowLeft size={16} /> Volver a grupos
        </button>
        <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>
      </section>
    );
  }

  if (!detalle) return <p className="text-slate-500">Cargando grupo...</p>;

  const nivel = NIVELES.find(([valor]) => valor === detalle.nivel)?.[1];
  const seccionActual = SECCIONES.find((s) => s.id === seccion);

  return (
    <section className="max-w-5xl">
      <button type="button" onClick={onVolver} className="mb-4 flex items-center gap-2 text-sm text-blue-700 hover:underline">
        <ArrowLeft size={16} /> Volver a grupos
      </button>

      <header className="mb-6">
        <h1 className="text-2xl font-semibold">{detalle.nombre}</h1>
        <p className="text-slate-600">{detalle.institucion_nombre} · {nivel} · {detalle.horario || "Sin horario registrado"}</p>
      </header>

      <nav className="mb-6 flex flex-wrap gap-2" aria-label="Secciones del grupo">
        {SECCIONES.map((s) => (
          <button
            key={s.id}
            type="button"
            onClick={() => setSeccion(s.id)}
            className={`rounded-lg px-3 py-1.5 text-sm transition ${
              seccion === s.id ? "bg-blue-50 font-medium text-blue-700 ring-1 ring-blue-500" : "bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
            }`}
          >
            {s.nombre}
          </button>
        ))}
      </nav>

      {seccion === "info" && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <Resumen titulo="Alumnos activos" valor={detalle.resumen.alumnos} />
            <Resumen titulo="Actividades" valor={detalle.resumen.actividades} />
            <Resumen titulo="Evaluaciones" valor={detalle.resumen.evaluaciones} />
          </div>

          <div>
            <h2 className="mb-3 font-semibold">Datos del grupo</h2>
            <FormGrupo
              grupo={detalle}
              onGuardado={(actualizado) => {
                setDetalle((previo) => ({ ...previo, ...actualizado }));
                setAviso("Cambios guardados.");
              }}
            />
            {aviso && <p className="mt-3 rounded-lg bg-green-50 p-3 text-sm text-green-700">{aviso}</p>}
          </div>

          <div className="rounded-xl border border-red-200 bg-white p-5">
            <h2 className="mb-1 font-semibold text-red-700">Eliminar grupo</h2>
            <p className="mb-4 text-sm text-slate-600">Borra el grupo junto con sus alumnos, actividades y evaluaciones.</p>
            <button type="button" onClick={eliminar} className="flex items-center gap-2 rounded-lg border border-red-300 px-4 py-2 text-red-700 hover:bg-red-50">
              <Trash2 size={16} /> Eliminar grupo
            </button>
          </div>
        </div>
      )}

      {seccion === "alumnos" && <Alumnos grupoId={grupoId} onCambio={recargarDetalle} />}
      {seccion === "actividades" && <EventosGrupo grupoId={grupoId} tipo="actividad" onCambio={recargarDetalle} />}
      {seccion === "evaluaciones" && <EventosGrupo grupoId={grupoId} tipo="evaluacion" onCambio={recargarDetalle} />}
      {seccion === "calificaciones" && <CalificacionesGrupo grupoId={grupoId} onCambio={recargarDetalle} />}
      {seccion === "historial" && <HistorialAlumnos grupoId={grupoId} />}

      {seccionActual?.fase && (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
          <h2 className="font-semibold">{seccionActual.nombre}</h2>
          <p className="mt-2 text-sm text-slate-600">
            Esta sección se construye en la fase {seccionActual.fase}: {seccionActual.descripcion}. Hoy no tiene funciones.
          </p>
        </div>
      )}
    </section>
  );
}

function Resumen({ titulo, valor }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm text-slate-600">{titulo}</p>
      <p className="mt-1 text-3xl font-semibold">{valor}</p>
    </div>
  );
}
