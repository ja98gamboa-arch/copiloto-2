import { useEffect, useState } from "react";
import { CheckCircle2, KeyRound, Loader2, Power, RefreshCw, Trash2, Wand2 } from "lucide-react";
import { api } from "../../api.js";
import { Campo, Tarjeta, boton, campo } from "./comun.jsx";

// Solo la persona desarrolladora de la plataforma ve este panel. La configuración aplica a todas las cuentas.

const PROVEEDORES_IA = [
  { id: "anthropic", nombre: "Anthropic Claude" },
  { id: "gemini", nombre: "Google Gemini" },
  { id: "openai", nombre: "OpenAI y compatibles (OpenAI, Groq, Mistral, DeepSeek, OpenRouter, Ollama…)" },
];

const TITULO_MOTIVO = {
  llave_invalida: "Error de autenticación",
  sin_permiso: "Falta de permisos",
  modelo_no_disponible: "Modelo no disponible",
  cuota: "Cuota o límite alcanzado",
  conexion: "Error de conexión",
  direccion: "Dirección incorrecta",
  sin_modelos: "No se encontraron modelos disponibles",
  no_detectado: "Proveedor no identificado",
};

const boton2 = "shrink-0 inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm hover:bg-slate-50 disabled:opacity-50";
const avisoClases = {
  ok: "border-green-200 bg-green-50 text-green-800",
  error: "border-red-200 bg-red-50 text-red-800",
};

export default function ConfiguracionIAServidor({ onAviso }) {
  const [config, setConfig] = useState(null);
  const [llave, setLlave] = useState("");
  const [proveedor, setProveedor] = useState("");
  const [modelo, setModelo] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [modelos, setModelos] = useState([]);
  const [pasos, setPasos] = useState([]);
  const [fase, setFase] = useState(null); // detectando | modelos | probando | guardando | activando
  const [aviso, setAviso] = useState(null);
  const [prueba, setPrueba] = useState(null);
  const ocupado = fase !== null;

  useEffect(() => {
    api("/ia/configuracion")
      .then((datos) => {
        setConfig(datos);
        setProveedor(datos.proveedor || "");
        setModelo(datos.modelo || "");
        setBaseUrl(datos.base_url || "");
        if (datos.guardada) {
          consultarModelos({ proveedorElegido: datos.proveedor, urlElegida: datos.base_url || "", silencioso: true });
        }
      })
      .catch((err) => setAviso({ tipo: "error", titulo: "Error", mensaje: err.message }));
  }, []);

  function aplicarModelos(r) {
    setModelos(r.modelos);
    setPasos(r.pasos);
    setModelo((actual) => (actual && r.modelos.some((m) => m.id === actual) ? actual : r.modelo_sugerido || ""));
  }

  function motivoAviso(r) {
    return { tipo: "error", titulo: TITULO_MOTIVO[r.motivo] || "Error", mensaje: r.mensaje };
  }

  async function detectar() {
    setPrueba(null);
    setAviso(null);
    setFase("detectando");
    try {
      const r = await api("/ia/detectar", { method: "POST", body: { llave: llave.trim(), base_url: baseUrl.trim() } });
      if (r.ok) {
        setProveedor(r.proveedor);
        if (r.base_url) setBaseUrl(r.base_url);
        aplicarModelos(r);
        setAviso({ tipo: "ok", titulo: "Configuración completada", mensaje: "Revise el modelo, pruebe la conexión y guarde." });
      } else {
        setModelos([]);
        setPasos([]);
        setAviso(motivoAviso(r));
      }
    } catch (err) {
      setAviso({ tipo: "error", titulo: "Error", mensaje: err.message });
    } finally {
      setFase(null);
    }
  }

  async function consultarModelos({ proveedorElegido = proveedor, urlElegida = baseUrl, silencioso = false } = {}) {
    if (!proveedorElegido) return;
    setPrueba(null);
    setFase("modelos");
    try {
      const r = await api("/ia/modelos", {
        method: "POST",
        body: { proveedor: proveedorElegido, llave: llave.trim(), base_url: urlElegida.trim() },
      });
      if (r.ok) {
        aplicarModelos(r);
        if (!silencioso) setAviso({ tipo: "ok", titulo: "Modelos actualizados", mensaje: `Se encontraron ${r.modelos.length} modelos disponibles.` });
      } else {
        setModelos([]);
        if (!silencioso) setAviso(motivoAviso(r));
      }
    } catch (err) {
      if (!silencioso) setAviso({ tipo: "error", titulo: "Error", mensaje: err.message });
    } finally {
      setFase(null);
    }
  }

  async function probar() {
    setPrueba(null);
    setFase("probando");
    try {
      const r = await api("/ia/probar", {
        method: "POST",
        body: { proveedor, modelo: modelo.trim(), llave: llave.trim(), base_url: proveedor === "openai" ? baseUrl.trim() : "" },
      });
      setPrueba(r.ok ? { ok: true, mensaje: r.mensaje } : { ok: false, mensaje: `${TITULO_MOTIVO[r.motivo] || "Error"}. ${r.mensaje}` });
    } catch (err) {
      setPrueba({ ok: false, mensaje: err.message });
    } finally {
      setFase(null);
    }
  }

  async function guardar(evento) {
    evento.preventDefault();
    setFase("guardando");
    try {
      const actualizado = await api("/ia/configuracion", {
        method: "PUT",
        body: { proveedor, modelo: modelo.trim(), llave: llave.trim(), base_url: proveedor === "openai" ? baseUrl.trim() : "" },
      });
      setConfig(actualizado);
      setLlave("");
      setAviso(null);
      onAviso?.("ok", "Configuración guardada. Todas las cuentas usan este proveedor.");
    } catch (err) {
      setAviso({ tipo: "error", titulo: "No se guardó", mensaje: err.message });
    } finally {
      setFase(null);
    }
  }

  async function cambiarActivo(activo) {
    setFase("activando");
    try {
      setConfig(await api("/ia/activo", { method: "POST", body: { activo } }));
      setAviso(null);
      onAviso?.("ok", activo ? "Servicio de IA activado." : "Servicio de IA desactivado para todas las cuentas.");
    } catch (err) {
      setAviso({ tipo: "error", titulo: "No se cambió el estado", mensaje: err.message });
    } finally {
      setFase(null);
    }
  }

  async function borrarLlave() {
    if (!window.confirm("¿Borrar la API Key guardada? El servicio se desactivará para todas las cuentas.")) return;
    setFase("guardando");
    try {
      await api("/ia/llave", { method: "DELETE" });
      setConfig(await api("/ia/configuracion"));
      setModelos([]);
      setPasos([]);
      setPrueba(null);
      onAviso?.("ok", "API Key borrada. El servicio quedó desactivado.");
    } catch (err) {
      setAviso({ tipo: "error", titulo: "Error", mensaje: err.message });
    } finally {
      setFase(null);
    }
  }

  const textoEstado = config?.activa
    ? `Activo: todas las cuentas usan ${config.nombre_proveedor}`
    : config?.guardada
      ? "Configurado, pero desactivado. Las cuentas no pueden usar la IA."
      : "Sin configurar. Las cuentas ven el servicio como no disponible.";

  return (
    <Tarjeta
      titulo="Inteligencia artificial del servidor"
      icono={KeyRound}
      descripcion="Configuración técnica exclusiva de la persona desarrolladora. Define el proveedor, el modelo y la llave para todas las cuentas. Las cuentas no ven ni modifican estos datos."
    >
      {config && (
        <div className="mb-4 flex items-start gap-3 text-sm">
          <CheckCircle2 className={`mt-0.5 ${config.activa ? "text-green-600" : "text-slate-400"}`} size={20} />
          <div>
            <p className="font-medium">{textoEstado}</p>
            {config.modelo && <p className="text-slate-600">Modelo: <code className="font-mono">{config.modelo}</code></p>}
            {config.base_url && <p className="text-slate-600">Dirección: <code className="font-mono">{config.base_url}</code></p>}
            {config.llave_guardada && <p className="text-slate-600">Llave guardada: <code className="font-mono">{config.llave_guardada}</code></p>}
          </div>
        </div>
      )}

      <div className="space-y-4">
        <Campo etiqueta="API Key">
          <div className="flex flex-wrap gap-3">
            <input
              type="password"
              autoComplete="off"
              className={`${campo} min-w-64 flex-1 font-mono`}
              placeholder="Pegue la API Key del servicio (Gemini, Claude u OpenAI)"
              value={llave}
              onChange={(e) => setLlave(e.target.value)}
              maxLength={200}
              disabled={ocupado}
            />
            <button type="button" onClick={detectar} disabled={ocupado || !llave.trim()} className={`${boton} inline-flex items-center gap-2`}>
              {fase === "detectando" ? <Loader2 size={16} className="animate-spin" /> : <Wand2 size={16} />}
              Detectar y configurar automáticamente
            </button>
          </div>
        </Campo>

        {fase === "detectando" && (
          <p className="text-sm text-slate-600">Detectando proveedor, validando la llave y consultando sus modelos…</p>
        )}

        {pasos.length > 0 && (
          <ul className="space-y-1 text-sm text-green-700">
            {pasos.map((paso) => (
              <li key={paso} className="flex items-center gap-2"><CheckCircle2 size={16} />{paso}</li>
            ))}
          </ul>
        )}

        {aviso && (
          <div className={`rounded-lg border p-3 text-sm ${avisoClases[aviso.tipo]}`}>
            <p className="font-medium">{aviso.titulo}</p>
            <p>{aviso.mensaje}</p>
          </div>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          <Campo etiqueta="Proveedor">
            <select
              className={campo}
              value={proveedor}
              disabled={ocupado}
              onChange={(e) => {
                setProveedor(e.target.value);
                setModelos([]);
                setModelo("");
                setPrueba(null);
              }}
            >
              <option value="">Se detecta con la API Key</option>
              {PROVEEDORES_IA.map((p) => (
                <option key={p.id} value={p.id}>{p.nombre}</option>
              ))}
            </select>
          </Campo>

          <Campo etiqueta="Modelo">
            <div className="flex gap-2">
              {modelos.length > 0 ? (
                <select className={`${campo} font-mono`} value={modelo} disabled={ocupado} onChange={(e) => setModelo(e.target.value)}>
                  {modelos.map((m) => (
                    <option key={m.id} value={m.id}>{m.nombre}</option>
                  ))}
                </select>
              ) : (
                <input
                  className={`${campo} font-mono`}
                  placeholder="Nombre del modelo"
                  value={modelo}
                  disabled={ocupado}
                  onChange={(e) => setModelo(e.target.value)}
                  maxLength={120}
                />
              )}
              <button type="button" onClick={() => consultarModelos()} disabled={ocupado || !proveedor} className={boton2}>
                {fase === "modelos" ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />}
                Actualizar modelos
              </button>
            </div>
          </Campo>

          {proveedor === "openai" && (
            <Campo etiqueta="Dirección del servicio (vacía = OpenAI)">
              <input
                className={`${campo} font-mono`}
                placeholder="https://api.ejemplo.com/v1  o  http://localhost:11434/v1"
                value={baseUrl}
                disabled={ocupado}
                onChange={(e) => setBaseUrl(e.target.value)}
                maxLength={300}
              />
            </Campo>
          )}
        </div>

        {prueba && (
          <p className={`rounded-lg border p-3 text-sm ${prueba.ok ? avisoClases.ok : avisoClases.error}`}>{prueba.mensaje}</p>
        )}

        <form onSubmit={guardar} className="flex flex-wrap items-center gap-3">
          <button type="button" onClick={probar} disabled={ocupado || !proveedor || !modelo.trim()} className={`${boton2} px-4 py-2`}>
            {fase === "probando" ? <Loader2 size={14} className="animate-spin" /> : null}
            Probar conexión
          </button>
          <button type="submit" disabled={ocupado || !proveedor || !modelo.trim()} className={boton}>
            Guardar configuración
          </button>
          {config?.guardada && (
            <button
              type="button"
              onClick={() => cambiarActivo(!config.activo)}
              disabled={ocupado}
              className={`${boton2} px-4 py-2`}
            >
              {fase === "activando" ? <Loader2 size={14} className="animate-spin" /> : <Power size={14} />}
              {config.activo ? "Desactivar servicio" : "Activar servicio"}
            </button>
          )}
          {config?.llave_guardada && (
            <button type="button" title="Borrar la API Key guardada" onClick={borrarLlave} disabled={ocupado} className="rounded-md p-2 text-red-600 hover:bg-red-50">
              <Trash2 size={16} />
            </button>
          )}
        </form>
      </div>

      <p className="mt-4 text-xs text-slate-500">
        La llave se guarda cifrada en el servidor. Después de guardarla, la app solo muestra el inicio y los últimos caracteres, y nunca la envía a las cuentas. Para servicios en la misma computadora (como Ollama), no se necesita llave.
      </p>
    </Tarjeta>
  );
}
