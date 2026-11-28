import { MODULOS } from "../components/Layout.jsx";

export default function Inicio({ usuario, onNavegar }) {
  const tarjetas = MODULOS.filter((m) => m.id !== "inicio");

  return (
    <section>
      <header className="mb-6">
        <h1 className="text-2xl font-semibold">Inicio</h1>
        <p className="text-slate-600">Hola, {usuario.username}. Elija un módulo para comenzar.</p>
      </header>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {tarjetas.map((modulo) => {
          const Icono = modulo.icono;
          return (
            <button
              key={modulo.id}
              type="button"
              onClick={() => onNavegar(modulo.id)}
              className="rounded-xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-blue-400 hover:shadow-md"
            >
              <Icono className="mb-3 text-blue-600" size={28} />
              <h2 className="font-semibold">{modulo.nombre}</h2>
              <p className="mt-1 text-sm text-slate-600">{modulo.descripcion}</p>
            </button>
          );
        })}
      </div>
    </section>
  );
}
