import { useState } from "react";
import { CheckCircle2, ShieldCheck } from "lucide-react";
import { api } from "../../api.js";
import { Campo, Tarjeta, boton, campo } from "./comun.jsx";

function VerificarCorreo({ usuario, onUsuarioActualizado, onAviso }) {
  const [codigo, setCodigo] = useState("");
  const [paso, setPaso] = useState("inicio");
  const [enviando, setEnviando] = useState(false);

  async function enviar() {
    setEnviando(true);
    try {
      const r = await api("/auth/verificar-correo/solicitar", { method: "POST" });
      onAviso("ok", r.mensaje);
      setPaso("codigo");
    } catch (err) {
      onAviso("error", err.message);
    } finally {
      setEnviando(false);
    }
  }

  async function confirmar(evento) {
    evento.preventDefault();
    setEnviando(true);
    try {
      const actualizado = await api("/auth/verificar-correo/confirmar", { method: "POST", body: { codigo: codigo.trim() } });
      onUsuarioActualizado(actualizado);
      onAviso("ok", "Correo verificado.");
      setPaso("inicio");
      setCodigo("");
    } catch (err) {
      onAviso("error", err.message);
    } finally {
      setEnviando(false);
    }
  }

  if (usuario.correo_verificado) {
    return (
      <p className="flex items-center gap-2 text-sm text-green-700">
        <CheckCircle2 size={18} /> Su correo {usuario.correo} está verificado.
      </p>
    );
  }
  if (!usuario.correo) {
    return <p className="text-sm text-slate-600">Primero registre su correo en Perfil personal.</p>;
  }
  if (paso === "codigo") {
    return (
      <form onSubmit={confirmar} className="flex flex-wrap items-end gap-3">
        <Campo etiqueta="Código recibido por correo">
          <input required minLength={10} maxLength={80} className={campo} value={codigo} onChange={(e) => setCodigo(e.target.value)} />
        </Campo>
        <button type="submit" disabled={enviando} className={boton}>Confirmar</button>
      </form>
    );
  }
  return (
    <div className="flex flex-wrap items-center gap-3">
      <p className="text-sm text-slate-600">La verificación es opcional y no bloquea su cuenta.</p>
      <button type="button" onClick={enviar} disabled={enviando} className="rounded-lg border border-slate-300 px-4 py-2 hover:bg-slate-50">
        Enviar código de verificación
      </button>
    </div>
  );
}

function CambiarClave({ onAviso }) {
  const vacio = { clave_actual: "", clave_nueva: "", confirmacion: "" };
  const [datos, setDatos] = useState(vacio);
  const [enviando, setEnviando] = useState(false);

  async function guardar(evento) {
    evento.preventDefault();
    setEnviando(true);
    try {
      await api("/auth/cambiar-clave", { method: "POST", body: datos });
      setDatos(vacio);
      onAviso("ok", "Contraseña actualizada.");
    } catch (err) {
      onAviso("error", err.message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form onSubmit={guardar} className="grid gap-4 md:grid-cols-3">
      <Campo etiqueta="Contraseña actual">
        <input type="password" required className={campo} value={datos.clave_actual} onChange={(e) => setDatos({ ...datos, clave_actual: e.target.value })} autoComplete="current-password" />
      </Campo>
      <Campo etiqueta="Contraseña nueva">
        <input type="password" required minLength={8} maxLength={128} className={campo} value={datos.clave_nueva} onChange={(e) => setDatos({ ...datos, clave_nueva: e.target.value })} autoComplete="new-password" />
      </Campo>
      <Campo etiqueta="Confirmar contraseña nueva">
        <input type="password" required minLength={8} maxLength={128} className={campo} value={datos.confirmacion} onChange={(e) => setDatos({ ...datos, confirmacion: e.target.value })} autoComplete="new-password" />
      </Campo>
      <div className="md:col-span-3">
        <button type="submit" disabled={enviando} className={boton}>Cambiar contraseña</button>
      </div>
    </form>
  );
}

export default function SeguridadCuenta({ usuario, onUsuarioActualizado, onAviso }) {
  return (
    <div className="space-y-6">
      <Tarjeta titulo="Correo verificado" icono={ShieldCheck} descripcion="Confirma que el correo es suyo. Sirve también para recuperar la contraseña.">
        <VerificarCorreo usuario={usuario} onUsuarioActualizado={onUsuarioActualizado} onAviso={onAviso} />
      </Tarjeta>
      <Tarjeta titulo="Cambiar contraseña" descripcion="Pida su contraseña actual para confirmar el cambio.">
        <CambiarClave onAviso={onAviso} />
      </Tarjeta>
    </div>
  );
}
