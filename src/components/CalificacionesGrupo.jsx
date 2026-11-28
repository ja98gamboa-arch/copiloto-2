import { useEffect, useState } from "react";
import { api } from "../api.js";

// Captura manual: el docente escribe cada calificación. La IA no asigna ni modifica calificaciones.
export default function CalificacionesGrupo({ grupoId, onCambio }) {
  const [datos, setDatos] = useState(null);
  const [borrador, setBorrador] = useState({});
  const [aviso, setAviso] = useState({ tipo: "", texto: "" });
  const [guardando, setGuardando] = useState(false);

  async function cargar() {
    try {
      setDatos(await api(`/grupos/${grupoId}/calificaciones`));
      setBorrador({});
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  useEffect(() => {
    cargar();
  }, [grupoId]);

  if (!datos) return <p className="text-slate-500">Cargando calificaciones...</p>;

  const eventos = [
    ...datos.actividades.map((a) => ({ tipo: "actividad", id: a.id, nombre: a.nombre, maxima: a.puntuacion_maxima })),
    ...datos.evaluaciones.map((e) => ({ tipo: "evaluacion", id: e.id, nombre: e.nombre, maxima: e.puntuacion_maxima })),
  ];

  const claveCelda = (alumnoId, tipo, itemId) => `${alumnoId}:${tipo}-${itemId}`;

  function valorMostrado(fila, evento) {
    const clave = claveCelda(fila.alumno.id, evento.tipo, evento.id);
    if (clave in borrador) return borrador[clave];
    const celda = fila.celdas[`${evento.tipo}-${evento.id}`];
    return celda ? String(celda.valor) : "";
  }

  async function guardarCelda(fila, evento) {
    const clave = claveCelda(fila.alumno.id, evento.tipo, evento.id);
    if (!(clave in borrador)) return;
    const texto = borrador[clave].trim();
    const valor = texto === "" ? null : Number(texto.replace(",", "."));

    if (valor !== null && (Number.isNaN(valor) || valor < 0 || valor > evento.maxima)) {
      setAviso({ tipo: "error", texto: `La calificación de ${fila.alumno.nombre} en «${evento.nombre}» debe estar entre 0 y ${evento.maxima}.` });
      return;
    }

    setGuardando(true);
    try {
      await api("/calificaciones", {
        method: "PUT",
        body: { alumno_id: fila.alumno.id, tipo: evento.tipo, item_id: evento.id, valor },
      });
      setAviso({ tipo: "", texto: "" });
      await cargar();
      onCambio?.();
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
      setBorrador((previo) => {
        const { [clave]: _descartado, ...resto } = previo;
        return resto;
      });
    } finally {
      setGuardando(false);
    }
  }

  if (eventos.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-600">
        <p className="font-medium">Todavía no hay actividades ni evaluaciones.</p>
        <p className="mt-1">Cree al menos una en las pestañas Actividades o Evaluaciones para empezar a capturar calificaciones.</p>
      </div>
    );
  }

  if (datos.alumnos.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-600">
        <p className="font-medium">Este grupo aún no tiene alumnos.</p>
        <p className="mt-1">Registre alumnos en la pestaña Alumnos para capturar calificaciones.</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-600">
        Escriba la calificación y salga de la casilla para guardarla. Deje la casilla vacía para quitar una calificación.
        El promedio se muestra sobre 10.
      </p>
      {aviso.texto && (
        <p className={`rounded-lg p-3 text-sm ${aviso.tipo === "error" ? "bg-red-50 text-red-700" : "bg-green-50 text-green-700"}`}>{aviso.texto}</p>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              <th className="sticky left-0 z-10 bg-slate-50 px-4 py-3 font-medium">Alumno</th>
              {eventos.map((ev) => (
                <th key={`${ev.tipo}-${ev.id}`} className="min-w-[120px] px-3 py-3 font-medium">
                  <span className="block">{ev.nombre}</span>
                  <span className="text-xs font-normal text-slate-500">{ev.tipo === "actividad" ? "Actividad" : "Evaluación"} · máx. {ev.maxima}</span>
                </th>
              ))}
              <th className="px-4 py-3 font-medium">Promedio</th>
            </tr>
          </thead>
          <tbody>
            {datos.alumnos.map((fila) => (
              <tr key={fila.alumno.id} className={`border-t border-slate-100 ${fila.alumno.activo ? "" : "text-slate-500"}`}>
                <td className="sticky left-0 z-10 bg-white px-4 py-2 font-medium">
                  {fila.alumno.apellidos}, {fila.alumno.nombre}
                  {!fila.alumno.activo && <span className="ml-2 rounded-full bg-slate-100 px-2 py-0.5 text-xs">Baja</span>}
                </td>
                {eventos.map((ev) => (
                  <td key={`${ev.tipo}-${ev.id}`} className="px-3 py-2">
                    <input
                      type="text"
                      inputMode="decimal"
                      disabled={guardando}
                      aria-label={`Calificación de ${fila.alumno.nombre} en ${ev.nombre}`}
                      value={valorMostrado(fila, ev)}
                      onChange={(e) => setBorrador({ ...borrador, [claveCelda(fila.alumno.id, ev.tipo, ev.id)]: e.target.value })}
                      onBlur={() => guardarCelda(fila, ev)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") e.currentTarget.blur();
                      }}
                      className="w-20 rounded-md border border-slate-300 px-2 py-1 text-center outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-200"
                    />
                  </td>
                ))}
                <td className="px-4 py-2 font-semibold">{fila.promedio ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
