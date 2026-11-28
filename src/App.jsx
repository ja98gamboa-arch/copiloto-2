import { useEffect, useState } from "react";
import { api, getToken, setToken } from "./api.js";
import { Acceso } from "./components/Acceso.jsx";
import Layout from "./components/Layout.jsx";
import Inicio from "./views/Inicio.jsx";
import Grupos from "./views/Grupos.jsx";
import Planeaciones from "./views/Planeaciones.jsx";
import Formatos from "./views/Formatos.jsx";
import Galeria from "./views/Galeria.jsx";
import Materiales from "./views/Materiales.jsx";
import Asistente from "./views/Asistente.jsx";
import Configuracion from "./views/Configuracion.jsx";

function Pantalla({ texto }) {
  return <div className="flex h-screen items-center justify-center p-6 text-center text-slate-600">{texto}</div>;
}

export default function App() {
  const [arranque, setArranque] = useState({ listo: false, inicializado: false, error: "" });
  const [usuario, setUsuario] = useState(null);
  const [vista, setVista] = useState("inicio");

  useEffect(() => {
    let vivo = true;
    (async () => {
      for (let intento = 0; intento < 90; intento++) {
        try {
          const estado = await api("/auth/estado");
          let sesion = null;
          if (getToken()) {
            try {
              sesion = await api("/auth/me");
            } catch {
              setToken(null);
            }
          }
          if (!vivo) return;
          setUsuario(sesion);
          setArranque({ listo: true, inicializado: estado.inicializado, error: "" });
          return;
        } catch {
          await new Promise((r) => setTimeout(r, 500));
        }
      }
      if (vivo) {
        setArranque({
          listo: true,
          inicializado: false,
          error: "No se pudo conectar con el servicio local. Revise la terminal donde se ejecuta el backend.",
        });
      }
    })();
    return () => {
      vivo = false;
    };
  }, []);

  function cerrarSesion() {
    setToken(null);
    setUsuario(null);
    setVista("inicio");
  }

  if (!arranque.listo) return <Pantalla texto="Conectando con el servicio local..." />;
  if (arranque.error) return <Pantalla texto={arranque.error} />;
  if (!usuario) return <Acceso inicializado={arranque.inicializado} onListo={setUsuario} />;

  return (
    <Layout usuario={usuario} vista={vista} onNavegar={setVista} onSalir={cerrarSesion}>
      {vista === "inicio" && <Inicio usuario={usuario} onNavegar={setVista} />}
      {vista === "grupos" && <Grupos />}
      {vista === "planeaciones" && <Planeaciones />}
      {vista === "formatos" && <Formatos />}
      {vista === "galeria" && <Galeria />}
      {vista === "materiales" && <Materiales />}
      {vista === "asistente" && <Asistente />}
      {vista === "configuracion" && <Configuracion usuario={usuario} onUsuarioActualizado={setUsuario} />}
    </Layout>
  );
}
