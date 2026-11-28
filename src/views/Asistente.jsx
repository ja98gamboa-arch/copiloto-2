import { useEffect, useRef, useState } from "react";
import { AlertTriangle, Send } from "lucide-react";
import { api } from "../api.js";

export default function Asistente() {
  const [estado, setEstado] = useState(null);
  const [mensajes, setMensajes] = useState([]);
  const [texto, setTexto] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState("");
  const finRef = useRef(null);

  useEffect(() => {
    api("/ia/estado").then(setEstado).catch((err) => setError(err.message));
    api("/ia/historial").then(setMensajes).catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    finRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [mensajes, enviando]);

  async function enviar(evento) {
    evento.preventDefault();
    const pregunta = texto.trim();
    if (!pregunta || enviando) return;
    setError("");
    setTexto("");
    setEnviando(true);
    setMensajes((previos) => [...previos, { rol: "usuario", contenido: pregunta }]);
    try {
      const respuesta = await api("/ia/chat", { method: "POST", body: { mensaje: pregunta } });
      if (respuesta.estado === "ia_no_configurada") {
        setError(respuesta.mensaje);
      } else {
        setMensajes((previos) => [...previos, { rol: "asistente", contenido: respuesta.respuesta }]);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setEnviando(false);
    }
  }

  const sinIA = estado && !estado.configurada;

  return (
    <section className="flex h-full max-w-4xl flex-col">
      <header className="mb-4">
        <h1 className="text-2xl font-semibold">Asistente IA</h1>
        <p className="text-slate-600">Consultas de planeación y programa. Cada respuesta indica si tiene fuente.</p>
      </header>

      {sinIA && (
        <div className="mb-4 flex gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-800">
          <AlertTriangle size={18} className="mt-0.5 shrink-0" />
          <p>El servicio de IA no está disponible temporalmente. Puede revisar el historial; las consultas volverán a estar disponibles cuando el servicio se active.</p>
        </div>
      )}

      <div className="flex-1 space-y-3 overflow-y-auto rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        {mensajes.length === 0 && <p className="text-sm text-slate-500">Escriba una consulta para comenzar.</p>}
        {mensajes.map((m, i) => (
          <div key={i} className={`max-w-[85%] whitespace-pre-wrap rounded-xl px-4 py-2 text-sm ${m.rol === "usuario" ? "ml-auto bg-blue-600 text-white" : "bg-slate-100 text-slate-800"}`}>
            {m.contenido}
          </div>
        ))}
        {enviando && <p className="text-sm text-slate-500">Procesando la consulta...</p>}
        <div ref={finRef} />
      </div>

      {error && <p className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      <form onSubmit={enviar} className="mt-3 flex gap-3">
        <textarea
          rows={2}
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          maxLength={4000}
          placeholder="Escriba su consulta..."
          className="flex-1 resize-none rounded-lg border border-slate-300 px-3 py-2 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-200"
        />
        <button type="submit" disabled={enviando || !texto.trim()} className="flex items-center gap-2 self-end rounded-lg bg-blue-600 px-4 py-2 text-white hover:bg-blue-700 disabled:opacity-50">
          <Send size={16} /> Enviar
        </button>
      </form>
    </section>
  );
}
