import { useState } from "react";
import { UserRound } from "lucide-react";
import { api } from "../../api.js";
import { Campo, Tarjeta, boton, campo } from "./comun.jsx";

export default function PerfilCuenta({ usuario, onUsuarioActualizado, onAviso }) {
  const [datos, setDatos] = useState({ nombre_completo: usuario.nombre_completo || "", correo: usuario.correo || "" });
  const [enviando, setEnviando] = useState(false);

  async function guardar(evento) {
    evento.preventDefault();
    setEnviando(true);
    try {
      const actualizado = await api("/auth/perfil", { method: "PUT", body: datos });
      onUsuarioActualizado(actualizado);
      onAviso("ok", "Perfil guardado.");
    } catch (err) {
      onAviso("error", err.message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <Tarjeta titulo="Perfil personal" icono={UserRound} descripcion="Estos datos identifican su cuenta. Solo usted los ve.">
      <form onSubmit={guardar} className="grid gap-4 md:grid-cols-2">
        <Campo etiqueta="Nombre completo">
          <input required minLength={3} maxLength={120} className={campo} value={datos.nombre_completo} onChange={(e) => setDatos({ ...datos, nombre_completo: e.target.value })} />
        </Campo>
        <Campo etiqueta="Correo electrónico">
          <input type="email" required maxLength={120} className={campo} value={datos.correo} onChange={(e) => setDatos({ ...datos, correo: e.target.value })} />
        </Campo>
        <div className="md:col-span-2 flex items-center gap-3">
          <button type="submit" disabled={enviando} className={boton}>{enviando ? "Guardando..." : "Guardar perfil"}</button>
          <span className="text-sm text-slate-600">Usuario: <strong>{usuario.username}</strong></span>
        </div>
      </form>
    </Tarjeta>
  );
}
