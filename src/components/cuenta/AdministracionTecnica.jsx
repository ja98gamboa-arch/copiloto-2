import { useEffect, useState } from "react";
import { Building2, ShieldAlert, UserPlus, Users, X } from "lucide-react";
import { api } from "../../api.js";
import { Campo, Tarjeta, boton, campo } from "./comun.jsx";

export default function AdministracionTecnica({ onAviso }) {
  const [instituciones, setInstituciones] = useState([]);
  const [usuarios, setUsuarios] = useState([]);
  const [nuevaInstitucion, setNuevaInstitucion] = useState("");
  const [seleccionada, setSeleccionada] = useState("");
  const [miembros, setMiembros] = useState([]);
  const [asignacion, setAsignacion] = useState({ user_id: "", rol: "docente" });
  const [nuevo, setNuevo] = useState({ username: "", password: "", role: "docente" });

  async function cargar() {
    try {
      setInstituciones(await api("/instituciones"));
      setUsuarios(await api("/auth/usuarios"));
    } catch (err) {
      onAviso("error", err.message);
    }
  }

  useEffect(() => {
    cargar();
  }, []);

  async function cargarMiembros(id) {
    setSeleccionada(id);
    setMiembros([]);
    if (!id) return;
    try {
      setMiembros(await api(`/instituciones/${id}/miembros`));
    } catch (err) {
      onAviso("error", err.message);
    }
  }

  async function crearInstitucion(evento) {
    evento.preventDefault();
    try {
      const creada = await api("/instituciones", { method: "POST", body: { nombre: nuevaInstitucion.trim() } });
      onAviso("ok", `Institución «${creada.nombre}» creada.`);
      setNuevaInstitucion("");
      cargar();
    } catch (err) {
      onAviso("error", err.message);
    }
  }

  async function cambiarActiva(institucion) {
    try {
      await api(`/instituciones/${institucion.id}`, { method: "PUT", body: { nombre: institucion.nombre, activa: !institucion.activa } });
      onAviso("ok", `«${institucion.nombre}» ${institucion.activa ? "desactivada" : "activada"}.`);
      cargar();
    } catch (err) {
      onAviso("error", err.message);
    }
  }

  async function asignar(evento) {
    evento.preventDefault();
    try {
      await api(`/instituciones/${seleccionada}/miembros`, { method: "POST", body: { user_id: Number(asignacion.user_id), rol: asignacion.rol } });
      onAviso("ok", "Persona asignada.");
      setAsignacion({ user_id: "", rol: "docente" });
      cargarMiembros(seleccionada);
    } catch (err) {
      onAviso("error", err.message);
    }
  }

  async function quitar(miembro) {
    if (!window.confirm(`¿Quitar a ${miembro.username} de esta institución?`)) return;
    try {
      await api(`/instituciones/${seleccionada}/miembros/${miembro.user_id}`, { method: "DELETE" });
      onAviso("ok", "Persona quitada.");
      cargarMiembros(seleccionada);
    } catch (err) {
      onAviso("error", err.message);
    }
  }

  async function crearUsuario(evento) {
    evento.preventDefault();
    try {
      const creado = await api("/auth/usuarios", { method: "POST", body: nuevo });
      onAviso("ok", `Cuenta «${creado.username}» creada.`);
      setNuevo({ username: "", password: "", role: "docente" });
      cargar();
    } catch (err) {
      onAviso("error", err.message);
    }
  }

  const sinMiembro = usuarios.filter((u) => !miembros.some((m) => m.user_id === u.id));

  return (
    <div className="space-y-6">
      <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        <ShieldAlert size={18} className="mt-0.5 shrink-0" />
        <p>
          Esta sección administra la aplicación. No muestra grupos, alumnos, planeaciones, calificaciones ni correos de las cuentas, y no tiene acceso a ellos.
        </p>
      </div>

      <Tarjeta titulo="Instituciones" icono={Building2} descripcion="Instituciones creadas por el administrador. Los espacios individuales no aparecen aquí.">
        <form onSubmit={crearInstitucion} className="mb-4 flex flex-wrap gap-3">
          <input required minLength={3} maxLength={120} placeholder="Nombre de la institución" className={`${campo} max-w-md`} value={nuevaInstitucion} onChange={(e) => setNuevaInstitucion(e.target.value)} />
          <button type="submit" className={boton}>Agregar institución</button>
        </form>
        {instituciones.length === 0 ? (
          <p className="text-sm text-slate-600">Todavía no hay instituciones creadas por el administrador.</p>
        ) : (
          <ul className="divide-y divide-slate-100 text-sm">
            {instituciones.map((i) => (
              <li key={i.id} className="flex items-center justify-between gap-3 py-2">
                <span className={i.activa ? "font-medium" : "text-slate-500 line-through"}>{i.nombre}</span>
                <button type="button" onClick={() => cambiarActiva(i)} className="rounded-lg border border-slate-300 px-3 py-1 hover:bg-slate-50">
                  {i.activa ? "Desactivar" : "Activar"}
                </button>
              </li>
            ))}
          </ul>
        )}

        {instituciones.length > 0 && (
          <div className="mt-6 border-t border-slate-100 pt-5">
            <h3 className="mb-3 flex items-center gap-2 font-medium"><Users size={16} /> Integrantes</h3>
            <select className={`${campo} max-w-md`} value={seleccionada} onChange={(e) => cargarMiembros(e.target.value)}>
              <option value="">Seleccione una institución</option>
              {instituciones.map((i) => (
                <option key={i.id} value={i.id}>{i.nombre}{i.activa ? "" : " (desactivada)"}</option>
              ))}
            </select>
            {seleccionada && (
              <div className="mt-4 space-y-4">
                <ul className="divide-y divide-slate-100 text-sm">
                  {miembros.map((m) => (
                    <li key={m.user_id} className="flex items-center justify-between py-2">
                      <span>{m.username} <span className="text-slate-500">· {m.rol}</span></span>
                      <button type="button" title="Quitar" onClick={() => quitar(m)} className="rounded-md p-1.5 text-red-600 hover:bg-red-50"><X size={16} /></button>
                    </li>
                  ))}
                </ul>
                <form onSubmit={asignar} className="flex flex-wrap items-end gap-3">
                  <Campo etiqueta="Persona">
                    <select required className={`${campo} min-w-[200px]`} value={asignacion.user_id} onChange={(e) => setAsignacion({ ...asignacion, user_id: e.target.value })}>
                      <option value="">Seleccione</option>
                      {sinMiembro.map((u) => (
                        <option key={u.id} value={u.id}>{u.username}</option>
                      ))}
                    </select>
                  </Campo>
                  <Campo etiqueta="Rol">
                    <select className={campo} value={asignacion.rol} onChange={(e) => setAsignacion({ ...asignacion, rol: e.target.value })}>
                      <option value="docente">Docente</option>
                      <option value="director">Director</option>
                    </select>
                  </Campo>
                  <button type="submit" className={boton}>Asignar</button>
                </form>
              </div>
            )}
          </div>
        )}
      </Tarjeta>

      <Tarjeta titulo="Crear cuenta manualmente" icono={UserPlus} descripcion="Opcional. Las personas también pueden crear su cuenta desde la pantalla de acceso.">
        <form onSubmit={crearUsuario} className="grid gap-4 md:grid-cols-3">
          <Campo etiqueta="Usuario">
            <input required minLength={3} maxLength={50} className={campo} value={nuevo.username} onChange={(e) => setNuevo({ ...nuevo, username: e.target.value })} />
          </Campo>
          <Campo etiqueta="Contraseña inicial">
            <input type="password" required minLength={8} maxLength={128} className={campo} value={nuevo.password} onChange={(e) => setNuevo({ ...nuevo, password: e.target.value })} />
          </Campo>
          <Campo etiqueta="Tipo de cuenta">
            <select className={campo} value={nuevo.role} onChange={(e) => setNuevo({ ...nuevo, role: e.target.value })}>
              <option value="docente">Individual</option>
              <option value="admin">Administrador técnico</option>
            </select>
          </Campo>
          <div className="md:col-span-3">
            <button type="submit" className={boton}>Crear cuenta</button>
          </div>
        </form>
      </Tarjeta>
    </div>
  );
}
