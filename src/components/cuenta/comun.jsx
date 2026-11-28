export const campo =
  "w-full rounded-lg border border-slate-300 px-3 py-2 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-200";

export const boton = "rounded-lg bg-blue-600 px-4 py-2 text-white hover:bg-blue-700 disabled:opacity-60";

export function Tarjeta({ titulo, descripcion, icono: Icono, children }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h2 className="flex items-center gap-2 font-semibold">
        {Icono && <Icono size={18} />} {titulo}
      </h2>
      {descripcion && <p className="mb-4 mt-1 text-sm text-slate-600">{descripcion}</p>}
      {children}
    </section>
  );
}

export function Campo({ etiqueta, children }) {
  return (
    <label className="text-sm">
      <span className="mb-1 block font-medium">{etiqueta}</span>
      {children}
    </label>
  );
}
