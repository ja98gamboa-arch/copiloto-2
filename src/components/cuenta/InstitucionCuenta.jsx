import { useEffect, useState } from "react";
import { Building2, Copy, Link2, Plus, Trash2 } from "lucide-react";
import { api } from "../../api.js";
import { Campo, Tarjeta, boton, campo } from "./comun.jsx";

function Invitaciones({ institucion, onAviso }) {
  const [lista, setLista] = useState([]);
  const [nueva, setNueva] = useState({ rol: "docente", dias: 7, usos_max: 25 });

  async function cargar() {
    try {
      setLista(await api(`/instituciones/${institucion.id}/invitaciones`));
    } catch (err) {
      onAviso("error", err.message);
    }
  }

  useEffect(() => {
    cargar();
  }, [institucion.id]);

  async function crear(evento) {
    evento.preventDefault();
    try {
      await api(`/instituciones/${institucion.id}/invitaciones`, { method: "POST", body: { ...nueva, dias: Number(nueva.dias), usos_max: Number(nueva.usos_max) } });
      onAviso("ok", "Código creado. Compártalo solo con las personas que deben unirse.");
      cargar();
    } catch (err) {
      onAviso("error", err.message);
    }
  }

  async function revocar(invitacion) {
    if (!window.confirm(`¿Desactivar el código ${invitacion.codigo}?`)) return;
    try {
      await api(`/instituciones/${institucion.id}/invitaciones/${invitacion.id}`, { method: "DELETE" });
      onAviso("ok", "Código desactivado.");
      cargar();
    } catch (err) {
      onAviso("error", err.message);
    }
  }

  return (
    <div className="mt-4 space-y-3 rounded-lg bg-slate-50 p-4">
      <h4 className="text-sm font-medium">Códigos de invitación de {institucion.nombre}</h4>
      <form onSubmit={crear} className="flex flex-wrap items-end gap-3 text-sm">
        <Campo etiqueta="Rol">
          <select className={campo} value={nueva.rol} onChange={(e) => setNueva({ ...nueva, rol: e.target.value })}>
            <option value="docente">Docente</option>
            <option value="director">Director</option>
          </select>
        </Campo>
        <Campo etiqueta="Vence en (días)">
          <input type="number" min={1} max={30} className={`${campo} w-28`} value={nueva.dias} onChange={(e) => setNueva({ ...nueva, dias: e.target.value })} />
        </Campo>
        <Campo etiqueta="Usos máximos">
          <input type="number" min={1} max={500} className={`${campo} w-28`} value={nueva.usos_max} onChange={(e) => setNueva({ ...nueva, usos_max: e.target.value })} />
        </Campo>
        <button type="submit" className={`${boton} flex items-center gap-2`}><Plus size={16} /> Crear código</button>
      </form>

      {lista.length === 0 ? (
        <p className="text-sm text-slate-600">Todavía no hay códigos.</p>
      ) : (
        <ul className="divide-y divide-slate-200 text-sm">
          {lista.map((i) => (
            <li key={i.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <span className="flex items-center gap-2">
                <code className="rounded bg-white px-2 py-0.5 font-mono">{i.codigo}</code>
                <button type="button" title="Copiar código" onClick={() => navigator.clipboard?.writeText(i.codigo)} className="text-slate-500 hover:text-slate-800">
                  <Copy size={14} />
                </button>
                <span className="text-slate-600">{i.rol} · usos {i.usos}/{i.usos_max}</span>
              </span>
              <span className="flex items-center gap-3">
                <span className={i.vigente ? "text-green-700" : "text-slate-500"}>{i.vigente ? "Vigente" : "No vigente"}</span>
                {i.vigente && (
                  <button type="button" title="Desactivar código" onClick={() => revocar(i)} className="rounded-md p-1.5 text-red-600 hover:bg-red-50">
                    <Trash2 size={14} />
                  </button>
                )}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function InstitucionCuenta({ onAviso }) {
  const [espacios, setEspacios] = useState([]);
  const [nombre, setNombre] = useState("");
  const [codigo, setCodigo] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function cargar() {
    try {
      setEspacios(await api("/instituciones/espacios"));
    } catch (err) {
      onAviso("error", err.message);
    }
  }

  useEffect(() => {
    cargar();
  }, []);

  async function crearInstitucion(evento) {
    evento.preventDefault();
    setEnviando(true);
    try {
      const creada = await api("/instituciones/nueva", { method: "POST", body: { nombre: nombre.trim() } });
      onAviso("ok", `Institución «${creada.nombre}» creada. Usted es su director.`);
      setNombre("");
      cargar();
    } catch (err) {
      onAviso("error", err.message);
    } finally {
      setEnviando(false);
    }
  }

  async function unirse(evento) {
    evento.preventDefault();
    setEnviando(true);
    try {
      const unido = await api("/instituciones/unirse", { method: "POST", body: { codigo: codigo.trim().toUpperCase() } });
      onAviso("ok", `Se unió a «${unido.nombre}» como ${unido.rol}.`);
      setCodigo("");
      cargar();
    } catch (err) {
      onAviso("error", err.message);
    } finally {
      setEnviando(false);
    }
  }

  const institucionesDirigidas = espacios.filter((e) => e.tipo === "institucional" && e.rol === "director");

  return (
    <div className="space-y-6">
      <Tarjeta titulo="Sus espacios de trabajo" icono={Building2} descripcion="Puede trabajar solo en su espacio individual. Una institución es opcional.">
        <ul className="divide-y divide-slate-100 text-sm">
          {espacios.map((e) => (
            <li key={e.id} className="flex items-center justify-between py-2">
              <span className="font-medium">{e.nombre}</span>
              <span className="text-slate-500">{e.tipo === "personal" ? "Individual" : `Institución · ${e.rol}`}</span>
            </li>
          ))}
        </ul>
      </Tarjeta>

      <Tarjeta titulo="Unirse a una institución" descripcion="Escriba el código que le compartió el director de la institución.">
        <form onSubmit={unirse} className="flex flex-wrap items-end gap-3">
          <Campo etiqueta="Código de invitación">
            <input required minLength={4} maxLength={16} className={`${campo} w-56 font-mono uppercase`} value={codigo} onChange={(e) => setCodigo(e.target.value)} />
          </Campo>
          <button type="submit" disabled={enviando} className={`${boton} flex items-center gap-2`}><Link2 size={16} /> Unirme</button>
        </form>
      </Tarjeta>

      <Tarjeta titulo="Registrar una institución" descripcion="Cualquier persona puede registrar una institución. Quien la registra queda como director y puede invitar a otros.">
        <form onSubmit={crearInstitucion} className="flex flex-wrap items-end gap-3">
          <Campo etiqueta="Nombre de la institución">
            <input required minLength={3} maxLength={120} className={`${campo} w-80`} value={nombre} onChange={(e) => setNombre(e.target.value)} />
          </Campo>
          <button type="submit" disabled={enviando} className={boton}>Registrar</button>
        </form>
      </Tarjeta>

      {institucionesDirigidas.map((i) => (
        <Tarjeta key={i.id} titulo={i.nombre} descripcion="Como director, puede crear códigos de invitación. Los integrantes no ven los grupos ni planeaciones de los demás.">
          <Invitaciones institucion={i} onAviso={onAviso} />
        </Tarjeta>
      ))}
    </div>
  );
}
