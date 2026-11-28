import { useState } from "react";
import { Bot, BookOpen, ChevronLeft, ChevronRight, FileText, FolderOpen, LayoutGrid, LogOut, Palette, Settings, Users } from "lucide-react";

export const MODULOS = [
  { id: "inicio", nombre: "Inicio", icono: LayoutGrid, descripcion: "Accesos rápidos a los módulos del sistema" },
  { id: "grupos", nombre: "Grupos", icono: Users, descripcion: "Perfil de cada grupo: horario, alumnos y recursos" },
  { id: "planeaciones", nombre: "Planeaciones", icono: BookOpen, descripcion: "Planeaciones didácticas por grupo y asignatura" },
  { id: "formatos", nombre: "Formatos", icono: FileText, descripcion: "Formatos propios en Word o Excel para llenar con la planeación" },
  { id: "galeria", nombre: "Galería de plantillas", icono: Palette, descripcion: "Elija el diseño de sus planeaciones en Word o PDF" },
  { id: "materiales", nombre: "Materiales de clase", icono: FolderOpen, descripcion: "Materiales de clase en PDF, Word o TXT por grupo y asignatura" },
  { id: "asistente", nombre: "Asistente IA", icono: Bot, descripcion: "Consultas con respuestas basadas en el programa" },
  { id: "configuracion", nombre: "Configuración", icono: Settings, descripcion: "Perfil, seguridad, instituciones y preferencias" },
];

export default function Layout({ usuario, vista, onNavegar, onSalir, children }) {
  const [contraido, setContraido] = useState(false);

  return (
    <div className="flex h-screen bg-slate-100 text-slate-800">
      <aside className={`flex flex-col border-r border-slate-200 bg-white transition-all ${contraido ? "w-16" : "w-60"}`}>
        <div className="flex items-center justify-between px-3 py-4">
          {!contraido && <span className="px-2 text-sm font-semibold">Copiloto Pedagógico</span>}
          <button
            type="button"
            onClick={() => setContraido(!contraido)}
            className="rounded-md p-2 hover:bg-slate-100"
            aria-label={contraido ? "Expandir menú" : "Contraer menú"}
            title={contraido ? "Expandir menú" : "Contraer menú"}
          >
            {contraido ? <ChevronRight size={18} /> : <ChevronLeft size={18} />}
          </button>
        </div>

        <nav className="flex-1 space-y-1 px-2">
          {MODULOS.map((modulo) => {
            const activo = vista === modulo.id;
            const Icono = modulo.icono;
            return (
              <button
                key={modulo.id}
                type="button"
                onClick={() => onNavegar(modulo.id)}
                title={modulo.nombre}
                className={`flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm transition ${
                  activo ? "bg-blue-50 font-medium text-blue-700 ring-1 ring-blue-500" : "hover:bg-slate-100"
                }`}
              >
                <Icono size={18} className="shrink-0" />
                {!contraido && <span>{modulo.nombre}</span>}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-200 p-3 text-xs text-slate-500">
          {!contraido && <p className="mb-2 truncate">Sesión: {usuario.username} ({usuario.role})</p>}
          <button
            type="button"
            onClick={onSalir}
            className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 hover:bg-slate-100"
          >
            <LogOut size={16} />
            {!contraido && <span>Cerrar sesión</span>}
          </button>
        </div>
      </aside>

      <main className="flex-1 overflow-y-auto p-8">{children}</main>
    </div>
  );
}
