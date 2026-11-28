import { useEffect, useState } from "react";
import { Plus, Users } from "lucide-react";
import { api } from "../api.js";
import FormGrupo, { NIVELES } from "../components/FormGrupo.jsx";
import GrupoDetalle from "./GrupoDetalle.jsx";

export default function Grupos() {
  const [grupos, setGrupos] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [abierto, setAbierto] = useState(null);
  const [creando, setCreando] = useState(false);

  async function cargar() {
    try {
      setGrupos(await api("/grupos"));
      setError("");
    } catch (err) {
      setError(err.message);
    } finally {
      setCargando(false);
    }
  }

  useEffect(() => {
    cargar();
  }, []);

  if (abierto) {
    return (
      <GrupoDetalle
        key={abierto}
        grupoId={abierto}
        onVolver={() => {
          setAbierto(null);
          cargar();
        }}
      />
    );
  }

  if (creando) {
    return (
      <section className="max-w-3xl">
        <header className="mb-6">
          <h1 className="text-2xl font-semibold">Nuevo grupo</h1>
          <p className="text-slate-600">Al guardar, se abrirá el detalle del grupo.</p>
        </header>
        <FormGrupo
          onGuardado={(nuevo) => {
            setCreando(false);
            setAbierto(nuevo.id);
          }}
          onCancelar={() => setCreando(false)}
        />
      </section>
    );
  }

  return (
    <section>
      <header className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Grupos</h1>
          <p className="text-slate-600">Seleccione un grupo para ver su información y sus secciones.</p>
        </div>
        <button type="button" onClick={() => setCreando(true)} className="flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-white hover:bg-blue-700">
          <Plus size={16} /> Nuevo grupo
        </button>
      </header>

      {error && <p className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {cargando && <p className="text-slate-500">Cargando grupos...</p>}

      {!cargando && grupos.length === 0 && (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
          <p className="font-medium">Aún no tiene grupos.</p>
          <p className="mt-1 text-sm text-slate-600">Cree su primer grupo con el botón "Nuevo grupo".</p>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {grupos.map((g) => (
          <button
            key={g.id}
            type="button"
            onClick={() => setAbierto(g.id)}
            className="rounded-xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-blue-400 hover:shadow-md"
          >
            <div className="mb-3 flex items-center gap-2 text-blue-600">
              <Users size={20} />
              <span className="text-sm">{NIVELES.find(([v]) => v === g.nivel)?.[1]}</span>
            </div>
            <h2 className="text-lg font-semibold">{g.nombre}</h2>
            <p className="mt-1 text-sm text-slate-600">{g.horario || "Sin horario registrado"}</p>
          </button>
        ))}
      </div>
    </section>
  );
}
