import { useEffect, useState } from "react";
import { api } from "../api.js";

const DIAS = [
  [0, "Lun"],
  [1, "Mar"],
  [2, "Mié"],
  [3, "Jue"],
  [4, "Vie"],
  [5, "Sáb"],
  [6, "Dom"],
];

function formatear(fecha) {
  if (!fecha) return "—";
  const [anio, mes, dia] = fecha.split("-");
  return `${dia}/${mes}/${anio}`;
}

export default function DosificacionGrupo({ grupoId, onCambio }) {
  const [datos, setDatos] = useState(null);
  const [dias, setDias] = useState([]);
  const [aviso, setAviso] = useState({ tipo: "", texto: "" });

  async function cargar() {
    try {
      const respuesta = await api(`/grupos/${grupoId}/dosificacion`);
      setDatos(respuesta);
      setDias(respuesta.dias_clase);
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  useEffect(() => {
    cargar();
  }, [grupoId]);

  function alternarDia(valor) {
    setDias((previos) => (previos.includes(valor) ? previos.filter((d) => d !== valor) : [...previos, valor].sort()));
  }

  async function guardarDias() {
    try {
      await api(`/grupos/${grupoId}/dias-clase`, { method: "PUT", body: { dias } });
      setAviso({ tipo: "ok", texto: "Días de clase guardados. La dosificación se recalculó." });
      await cargar();
      onCambio?.();
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message });
    }
  }

  if (!datos) return <p className="text-slate-500">Cargando dosificación...</p>;

  const cambioDias = JSON.stringify(dias) !== JSON.stringify(datos.dias_clase);

  return (
    <div className="space-y-6">
      <p className="text-sm text-slate-600">
        Reparte los temas de cada planeación en los días de clase del grupo. Si se pierde una clase, márquela como suspendida
        en la pestaña Asistencia y los temas se recorren solos.
      </p>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-3 font-semibold">Días de clase</h2>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Días de clase">
          {DIAS.map(([valor, texto]) => (
            <button
              key={valor}
              type="button"
              aria-pressed={dias.includes(valor)}
              onClick={() => alternarDia(valor)}
              className={`rounded-lg px-3 py-1.5 text-sm transition ${
                dias.includes(valor) ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              {texto}
            </button>
          ))}
        </div>
        <div className="mt-4 flex items-center justify-between gap-3">
          <p className="text-sm text-slate-600">
            Días perdidos: {datos.dias_perdidos.length ? datos.dias_perdidos.map(formatear).join(", ") : "ninguno"}
          </p>
          <button
            type="button"
            onClick={guardarDias}
            disabled={!cambioDias}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm text-white hover:bg-blue-700 disabled:opacity-50"
          >
            Guardar días
          </button>
        </div>
      </div>

      {aviso.texto && (
        <p className={`rounded-lg p-3 text-sm ${aviso.tipo === "ok" ? "bg-green-50 text-green-700" : "bg-red-50 text-red-700"}`}>{aviso.texto}</p>
      )}

      {datos.planeaciones.length === 0 ? (
        <p className="text-sm text-slate-600">Este grupo no tiene planeaciones. Cree una en la sección Planeaciones.</p>
      ) : (
        datos.planeaciones.map((plan) => (
          <div key={plan.id} className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div>
              <h2 className="font-semibold">{plan.titulo}</h2>
              <p className="text-sm text-slate-600">{plan.asignatura}</p>
            </div>

            {plan.pendiente ? (
              <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">{plan.pendiente}</p>
            ) : (
              <>
                <p className="text-sm text-slate-600">
                  Sesiones disponibles: {plan.sesiones_disponibles} · Necesarias: {plan.sesiones_necesarias}
                  {plan.faltan > 0 && (
                    <span className="ml-2 font-medium text-red-700">Faltan {plan.faltan} sesiones para cubrir todos los temas.</span>
                  )}
                </p>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="text-left text-slate-600">
                      <tr>
                        <th className="py-2 pr-4">Tema</th>
                        <th className="py-2 pr-4">Sesiones</th>
                        <th className="py-2 pr-4">Inicia</th>
                        <th className="py-2">Termina</th>
                      </tr>
                    </thead>
                    <tbody>
                      {plan.temas.map((t, i) => (
                        <tr key={i} className={`border-t border-slate-100 ${t.fuera_de_periodo ? "text-red-700" : ""}`}>
                          <td className="py-2 pr-4">{t.tema}</td>
                          <td className="py-2 pr-4">{t.sesiones}</td>
                          <td className="py-2 pr-4">{formatear(t.inicio)}</td>
                          <td className="py-2">{t.fuera_de_periodo ? "Fuera de periodo" : formatear(t.fin)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        ))
      )}
    </div>
  );
}
