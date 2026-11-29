import { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { api } from "../api.js";

export const NIVELES = [
  ["preescolar", "Preescolar"],
  ["primaria", "Primaria"],
  ["secundaria", "Secundaria"],
  ["preparatoria", "Preparatoria"],
  ["universidad", "Universidad"],
];

const VACIO = { nombre: "", nivel: "secundaria", institucion_id: "", horario: "", recursos: "" };

const campo = "w-full rounded-lg border border-slate-300 px-3 py-2 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-200";

// Crea un grupo (si no hay id) o actualiza el existente.
// Un grupo pertenece a una institución al crearse; después no se puede cambiar de institución.
export default function FormGrupo({ grupo, onGuardado, onCancelar }) {
  const [form, setForm] = useState(() =>
    grupo
      ? { nombre: grupo.nombre, nivel: grupo.nivel, horario: grupo.horario, recursos: grupo.recursos }
      : VACIO
  );
  const [instituciones, setInstituciones] = useState(null);
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);

  useEffect(() => {
    if (grupo) return;
    api("/instituciones/espacios")
      .then((lista) => {
        setInstituciones(lista);
        if (lista.length === 1) setForm((f) => ({ ...f, institucion_id: String(lista[0].id) }));
      })
      .catch((err) => setError(err.message));
  }, [grupo]);

  function cambiar(nombre, valor) {
    setForm((f) => ({ ...f, [nombre]: valor }));
  }

  async function guardar(evento) {
    evento.preventDefault();
    setError("");
    setEnviando(true);
    try {
      const guardado = grupo
        ? await api(`/grupos/${grupo.id}`, {
            method: "PUT",
            body: { nombre: form.nombre, nivel: form.nivel, horario: form.horario, recursos: form.recursos },
          })
        : await api("/grupos", {
            method: "POST",
            body: { ...form, institucion_id: Number(form.institucion_id) },
          });
      onGuardado(guardado);
    } catch (err) {
      setError(err.message);
    } finally {
      setEnviando(false);
    }
  }

  const sinInstituciones = !grupo && instituciones && instituciones.length === 0;

  return (
    <form onSubmit={guardar} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="grid gap-4 md:grid-cols-2">
        <label className="text-sm">
          <span className="mb-1 block font-medium">Nombre del grupo</span>
          <input className={campo} value={form.nombre} onChange={(e) => cambiar("nombre", e.target.value)} required maxLength={40} placeholder="Ej. 2°A" />
        </label>
        <label className="text-sm">
          <span className="mb-1 block font-medium">Nivel</span>
          <select className={campo} value={form.nivel} onChange={(e) => cambiar("nivel", e.target.value)}>
            {NIVELES.map(([valor, texto]) => (
              <option key={valor} value={valor}>{texto}</option>
            ))}
          </select>
        </label>

        {grupo ? (
          <div className="text-sm md:col-span-2">
            <span className="mb-1 block font-medium">Institución</span>
            <p className="rounded-lg bg-slate-50 px-3 py-2 text-slate-700">{grupo.institucion_nombre}</p>
          </div>
        ) : (
          <label className="text-sm md:col-span-2">
            <span className="mb-1 block font-medium">Institución</span>
            <select
              className={campo}
              required
              disabled={!instituciones || instituciones.length === 0}
              value={form.institucion_id}
              onChange={(e) => cambiar("institucion_id", e.target.value)}
            >
              <option value="">{instituciones ? "Seleccione una institución" : "Cargando..."}</option>
              {(instituciones || []).map((i) => (
                <option key={i.id} value={i.id}>{i.nombre}</option>
              ))}
            </select>
          </label>
        )}

        <label className="text-sm">
          <span className="mb-1 block font-medium">Horario</span>
          <input className={campo} value={form.horario} onChange={(e) => cambiar("horario", e.target.value)} maxLength={120} placeholder="Ej. Lunes y miércoles 7:00-8:00" />
        </label>
        <label className="text-sm md:col-span-2">
          <span className="mb-1 block font-medium">Recursos disponibles en el aula</span>
          <textarea rows={3} maxLength={1000} className={campo} value={form.recursos} onChange={(e) => cambiar("recursos", e.target.value)} placeholder="Ej. Proyector, bocinas, laboratorio de cómputo" />
        </label>
      </div>

      {sinInstituciones && (
        <p className="mt-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-800">
          No hay un espacio disponible para crear grupos. Revise Configuración: su espacio personal se crea al iniciar sesión.
        </p>
      )}
      {error && <p className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      <div className="mt-6 flex gap-3">
        <button type="submit" disabled={enviando || sinInstituciones} className="flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-white hover:bg-blue-700 disabled:opacity-60">
          <Save size={16} /> {enviando ? "Guardando..." : "Guardar"}
        </button>
        {onCancelar && (
          <button type="button" onClick={onCancelar} className="rounded-lg border border-slate-300 px-4 py-2 hover:bg-slate-50">
            Cancelar
          </button>
        )}
      </div>
    </form>
  );
}