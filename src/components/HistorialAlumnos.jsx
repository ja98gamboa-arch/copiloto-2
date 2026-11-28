import { useEffect, useState } from "react";
import { api } from "../api.js";

// Solo lectura: los promedios y el orden vienen del backend. Ningún dato se inventa en el cliente.
export default function HistorialAlumnos({ grupoId }) {
  const [alumnos, setAlumnos] = useState(null);
  const [alumnoId, setAlumnoId] = useState("");
  const [historial, setHistorial] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api(`/grupos/${grupoId}/alumnos`)
      .then((lista) => {
        setAlumnos(lista);
        setAlumnoId((actual) => (actual && lista.some((a) => String(a.id) === actual) ? actual : lista[0] ? String(lista[0].id) : ""));
      })
      .catch((err) => setError(err.message));
  }, [grupoId]);

  useEffect(() => {
    if (!alumnoId) {
      setHistorial(null);
      return;
    }
    setHistorial(null);
    setError("");
    api(`/alumnos/${alumnoId}/historial`)
      .then(setHistorial)
      .catch((err) => setError(err.message));
  }, [alumnoId]);

  if (error && !alumnos) return <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>;
  if (!alumnos) return <p className="text-slate-500">Cargando alumnos...</p>;

  if (alumnos.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-600">
        <p className="font-medium">Este grupo aún no tiene alumnos.</p>
        <p className="mt-1">Registre alumnos en la pestaña Alumnos para ver su historial.</p>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div>
        <label htmlFor="alumno-historial" className="mb-1 block text-sm font-medium text-slate-700">Alumno</label>
        <select
          id="alumno-historial"
          value={alumnoId}
          onChange={(e) => setAlumnoId(e.target.value)}
          className="w-full max-w-md rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-200"
        >
          {alumnos.map((a) => (
            <option key={a.id} value={a.id}>
              {a.apellidos}, {a.nombre}{a.activo ? "" : " (baja)"}
            </option>
          ))}
        </select>
      </div>

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      {historial && (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <Promedio titulo="Promedio general" valor={historial.promedio} />
            <Promedio titulo="Promedio de actividades" valor={historial.promedio_actividades} />
            <Promedio titulo="Promedio de evaluaciones" valor={historial.promedio_evaluaciones} />
          </div>

          {historial.calificaciones.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center text-sm text-slate-600">
              Este alumno todavía no tiene calificaciones capturadas.
            </div>
          ) : (
            <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
              <table className="min-w-full text-left text-sm">
                <thead className="bg-slate-50 text-slate-600">
                  <tr>
                    <th className="px-4 py-3 font-medium">Evento</th>
                    <th className="px-4 py-3 font-medium">Tipo</th>
                    <th className="px-4 py-3 font-medium">Fecha</th>
                    <th className="px-4 py-3 font-medium">Calificación</th>
                    <th className="px-4 py-3 font-medium">Sobre 10</th>
                    <th className="px-4 py-3 font-medium">Observación</th>
                  </tr>
                </thead>
                <tbody>
                  {historial.calificaciones.map((r, i) => (
                    <tr key={`${r.tipo}-${r.evento}-${i}`} className="border-t border-slate-100">
                      <td className="px-4 py-2 font-medium">{r.evento}</td>
                      <td className="px-4 py-2">{r.tipo === "actividad" ? "Actividad" : "Evaluación"}</td>
                      <td className="px-4 py-2">{r.fecha || "Sin fecha"}</td>
                      <td className="px-4 py-2">{r.valor} / {r.maxima}</td>
                      <td className="px-4 py-2">{r.sobre_diez ?? "—"}</td>
                      <td className="px-4 py-2 text-slate-600">{r.observacion || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}

function Promedio({ titulo, valor }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm text-slate-600">{titulo}</p>
      <p className="mt-1 text-3xl font-semibold">{valor ?? "—"}</p>
      <p className="mt-1 text-xs text-slate-500">Sobre 10</p>
    </div>
  );
}
