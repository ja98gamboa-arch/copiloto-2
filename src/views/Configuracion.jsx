import { useState } from "react";
import { Building2, KeyRound, Settings2, ShieldCheck, SlidersHorizontal, UserRound, Wrench } from "lucide-react";
import AdministracionTecnica from "../components/cuenta/AdministracionTecnica.jsx";
import ConfiguracionIAServidor from "../components/cuenta/ConfiguracionIAServidor.jsx";
import InstitucionCuenta from "../components/cuenta/InstitucionCuenta.jsx";
import PerfilCuenta from "../components/cuenta/PerfilCuenta.jsx";
import PreferenciasCuenta from "../components/cuenta/PreferenciasCuenta.jsx";
import SeguridadCuenta from "../components/cuenta/SeguridadCuenta.jsx";

function Aviso({ aviso }) {
  if (!aviso.texto) return null;
  return (
    <p className={`rounded-lg p-3 text-sm ${aviso.tipo === "ok" ? "bg-green-50 text-green-700" : "bg-red-50 text-red-700"}`}>
      {aviso.texto}
    </p>
  );
}

export default function Configuracion({ usuario, onUsuarioActualizado }) {
  // La IA del servidor es exclusiva del desarrollador. Administración técnica la ven administrador y desarrollador.
  const esAdministrador = usuario.role === "admin" || usuario.role === "desarrollador";
  const esDesarrollador = usuario.role === "desarrollador";
  const secciones = [
    { id: "perfil", nombre: "Perfil personal", icono: UserRound },
    { id: "institucion", nombre: "Instituciones", icono: Building2 },
    { id: "seguridad", nombre: "Seguridad", icono: ShieldCheck },
    { id: "preferencias", nombre: "Preferencias", icono: SlidersHorizontal },
    ...(esAdministrador ? [{ id: "administracion", nombre: "Administración técnica", icono: Wrench }] : []),
    ...(esDesarrollador ? [{ id: "ia", nombre: "Inteligencia artificial", icono: KeyRound }] : []),
  ];
  const [activa, setActiva] = useState("perfil");
  const [aviso, setAviso] = useState({ tipo: "", texto: "" });
  const mostrarAviso = (tipo, texto) => setAviso({ tipo, texto });

  const Seccion = {
    perfil: () => <PerfilCuenta usuario={usuario} onUsuarioActualizado={onUsuarioActualizado} onAviso={mostrarAviso} />,
    institucion: () => <InstitucionCuenta onAviso={mostrarAviso} />,
    seguridad: () => <SeguridadCuenta usuario={usuario} onUsuarioActualizado={onUsuarioActualizado} onAviso={mostrarAviso} />,
    preferencias: () => <PreferenciasCuenta onAviso={mostrarAviso} />,
    administracion: () => <AdministracionTecnica onAviso={mostrarAviso} />,
    ia: () => <ConfiguracionIAServidor onAviso={mostrarAviso} />,
  }[activa];

  return (
    <section className="max-w-4xl space-y-6">
      <header>
        <h1 className="flex items-center gap-2 text-2xl font-semibold"><Settings2 size={24} /> Configuración</h1>
        <p className="text-slate-600">Su cuenta, sus instituciones y sus preferencias.</p>
      </header>

      <nav className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {secciones.map((s) => {
          const Icono = s.icono;
          const actual = s.id === activa;
          return (
            <button
              key={s.id}
              type="button"
              onClick={() => {
                setActiva(s.id);
                setAviso({ tipo: "", texto: "" });
              }}
              className={`flex items-center gap-2 rounded-lg px-3 py-2 text-sm transition ${actual ? "bg-blue-600 text-white" : "text-slate-700 hover:bg-slate-100"}`}
            >
              <Icono size={16} /> {s.nombre}
            </button>
          );
        })}
      </nav>

      <Aviso aviso={aviso} />
      {Seccion && Seccion()}
    </section>
  );
}
