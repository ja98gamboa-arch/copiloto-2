import { useState } from "react";
import { api, setToken } from "../api.js";

const campo =
  "mb-4 w-full rounded-lg border border-slate-300 px-3 py-2 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-200";

function Etiqueta({ children }) {
  return <label className="mb-1 block text-sm font-medium">{children}</label>;
}

function Error({ texto }) {
  if (!texto) return null;
  return <p className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{texto}</p>;
}

function Boton({ enviando, children }) {
  return (
    <button
      type="submit"
      disabled={enviando}
      className="w-full rounded-lg bg-blue-600 py-2.5 font-medium text-white transition hover:bg-blue-700 disabled:opacity-60"
    >
      {enviando ? "Procesando..." : children}
    </button>
  );
}

function Enlace({ onClick, children }) {
  return (
    <button type="button" onClick={onClick} className="text-sm text-blue-700 hover:underline">
      {children}
    </button>
  );
}

const VACIO_REGISTRO = { nombre_completo: "", correo: "", username: "", password: "", password_confirmacion: "", acepta_aviso: false };

export function Acceso({ inicializado, onListo }) {
  const [modo, setModo] = useState(inicializado ? "login" : "registro");
  const [identificador, setIdentificador] = useState("");
  const [clave, setClave] = useState("");
  const [registro, setRegistro] = useState(VACIO_REGISTRO);
  const [correoRecuperacion, setCorreoRecuperacion] = useState("");
  const [codigo, setCodigo] = useState("");
  const [claveNueva, setClaveNueva] = useState({ clave_nueva: "", confirmacion: "" });
  const [error, setError] = useState("");
  const [aviso, setAviso] = useState("");
  const [enviando, setEnviando] = useState(false);

  function cambiarModo(nuevo) {
    setError("");
    setAviso("");
    setModo(nuevo);
  }

  async function ejecutar(accion) {
    setError("");
    setAviso("");
    setEnviando(true);
    try {
      await accion();
    } catch (err) {
      setError(err.message);
    } finally {
      setEnviando(false);
    }
  }

  function iniciarSesion(evento) {
    evento.preventDefault();
    ejecutar(async () => {
      const respuesta = await api("/auth/login", { method: "POST", body: { username: identificador.trim(), password: clave } });
      setToken(respuesta.access_token);
      onListo(respuesta.usuario);
    });
  }

  function crearCuenta(evento) {
    evento.preventDefault();
    ejecutar(async () => {
      const respuesta = await api("/auth/registro", {
        method: "POST",
        body: { ...registro, correo: registro.correo.trim(), username: registro.username.trim(), nombre_completo: registro.nombre_completo.trim() },
      });
      setToken(respuesta.access_token);
      onListo(respuesta.usuario);
    });
  }

  function pedirCodigo(evento) {
    evento.preventDefault();
    ejecutar(async () => {
      const respuesta = await api("/auth/recuperar/solicitar", { method: "POST", body: { correo: correoRecuperacion.trim() } });
      setAviso(respuesta.mensaje);
      setModo("confirmar");
    });
  }

  function nuevaClave(evento) {
    evento.preventDefault();
    ejecutar(async () => {
      await api("/auth/recuperar/confirmar", { method: "POST", body: { codigo: codigo.trim(), ...claveNueva } });
      setClave("");
      setAviso("Contraseña actualizada. Ya puede iniciar sesión.");
      setModo("login");
    });
  }

  const titulo = "Copiloto Pedagógico";

  if (modo === "registro") {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <form onSubmit={crearCuenta} className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <h1 className="text-xl font-semibold">{titulo}</h1>
          <p className="mb-5 mt-1 text-sm text-slate-600">
            {inicializado ? "Cree su cuenta. No necesita aprobación ni una institución." : "Cree la primera cuenta. Será la administradora técnica de este servidor."}
          </p>

          <Etiqueta>Nombre completo</Etiqueta>
          <input className={campo} value={registro.nombre_completo} onChange={(e) => setRegistro({ ...registro, nombre_completo: e.target.value })} required minLength={3} maxLength={120} autoComplete="name" />
          <Etiqueta>Correo electrónico</Etiqueta>
          <input type="email" className={campo} value={registro.correo} onChange={(e) => setRegistro({ ...registro, correo: e.target.value })} required maxLength={120} autoComplete="email" />
          <Etiqueta>Nombre de usuario</Etiqueta>
          <input className={campo} value={registro.username} onChange={(e) => setRegistro({ ...registro, username: e.target.value })} required minLength={3} maxLength={50} autoComplete="username" />
          <Etiqueta>Contraseña</Etiqueta>
          <input type="password" className={campo} value={registro.password} onChange={(e) => setRegistro({ ...registro, password: e.target.value })} required minLength={8} maxLength={128} autoComplete="new-password" />
          <Etiqueta>Confirmar contraseña</Etiqueta>
          <input type="password" className={campo} value={registro.password_confirmacion} onChange={(e) => setRegistro({ ...registro, password_confirmacion: e.target.value })} required minLength={8} maxLength={128} autoComplete="new-password" />

          <label className="mb-5 flex gap-2 text-sm text-slate-700">
            <input type="checkbox" className="mt-1" checked={registro.acepta_aviso} onChange={(e) => setRegistro({ ...registro, acepta_aviso: e.target.checked })} required />
            <span>
              Acepto el aviso de privacidad. Mis grupos, alumnos, planeaciones y calificaciones solo los veo yo. El
              administrador técnico no puede consultarlos desde la aplicación.
            </span>
          </label>

          <Error texto={error} />
          <Boton enviando={enviando}>Crear cuenta</Boton>
          {inicializado && (
            <p className="mt-4 text-center text-sm">
              ¿Ya tiene cuenta? <Enlace onClick={() => cambiarModo("login")}>Iniciar sesión</Enlace>
            </p>
          )}
        </form>
      </div>
    );
  }

  if (modo === "recuperar" || modo === "confirmar") {
    const esConfirmar = modo === "confirmar";
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <form onSubmit={esConfirmar ? nuevaClave : pedirCodigo} className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <h1 className="text-xl font-semibold">Recuperar contraseña</h1>
          {!esConfirmar ? (
            <>
              <p className="mb-5 mt-1 text-sm text-slate-600">Escriba el correo de su cuenta y le enviaremos un código.</p>
              <Etiqueta>Correo electrónico</Etiqueta>
              <input type="email" className={campo} value={correoRecuperacion} onChange={(e) => setCorreoRecuperacion(e.target.value)} required autoComplete="email" />
              <Error texto={error} />
              <Boton enviando={enviando}>Enviar código</Boton>
            </>
          ) : (
            <>
              <p className="mb-5 mt-1 text-sm text-slate-600">{aviso || "Escriba el código que llegó a su correo y la contraseña nueva."}</p>
              <Etiqueta>Código</Etiqueta>
              <input className={campo} value={codigo} onChange={(e) => setCodigo(e.target.value)} required minLength={10} maxLength={80} />
              <Etiqueta>Contraseña nueva</Etiqueta>
              <input type="password" className={campo} value={claveNueva.clave_nueva} onChange={(e) => setClaveNueva({ ...claveNueva, clave_nueva: e.target.value })} required minLength={8} maxLength={128} autoComplete="new-password" />
              <Etiqueta>Confirmar contraseña nueva</Etiqueta>
              <input type="password" className={campo} value={claveNueva.confirmacion} onChange={(e) => setClaveNueva({ ...claveNueva, confirmacion: e.target.value })} required minLength={8} maxLength={128} autoComplete="new-password" />
              <Error texto={error} />
              <Boton enviando={enviando}>Guardar contraseña</Boton>
            </>
          )}
          <p className="mt-4 text-center text-sm">
            <Enlace onClick={() => cambiarModo("login")}>Volver a iniciar sesión</Enlace>
          </p>
        </form>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-6">
      <form onSubmit={iniciarSesion} className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <h1 className="text-xl font-semibold">{titulo}</h1>
        <p className="mb-6 mt-1 text-sm text-slate-600">Inicie sesión para continuar.</p>

        <Etiqueta>Usuario o correo</Etiqueta>
        <input className={campo} value={identificador} onChange={(e) => setIdentificador(e.target.value)} autoComplete="username" required minLength={3} />

        <Etiqueta>Contraseña</Etiqueta>
        <input type="password" className={campo} value={clave} onChange={(e) => setClave(e.target.value)} autoComplete="current-password" required minLength={1} />

        {aviso && <p className="mb-4 rounded-lg bg-green-50 p-3 text-sm text-green-700">{aviso}</p>}
        <Error texto={error} />
        <Boton enviando={enviando}>Entrar</Boton>

        <div className="mt-4 flex items-center justify-between">
          <Enlace onClick={() => cambiarModo("registro")}>Crear cuenta</Enlace>
          <Enlace onClick={() => cambiarModo("recuperar")}>¿Olvidó su contraseña?</Enlace>
        </div>
      </form>
    </div>
  );
}
