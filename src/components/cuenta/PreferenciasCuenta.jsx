import { useEffect, useState } from "react";
import { SlidersHorizontal } from "lucide-react";
import { api } from "../../api.js";
import { guardarPlantilla } from "../../plantillas.js";
import { Campo, Tarjeta, boton, campo } from "./comun.jsx";

const PLANTILLAS = [
  ["institucional", "Institucional"],
  ["minimalista", "Minimalista"],
  ["academico", "Académico"],
  ["moderno", "Moderno"],
  ["creativo", "Creativo"],
  ["clasico", "Clásico"],
];

export default function PreferenciasCuenta({ onAviso }) {
  const [plantilla, setPlantilla] = useState("institucional");

  useEffect(() => {
    api("/auth/preferencias").then((p) => setPlantilla(p.plantilla_predeterminada)).catch((err) => onAviso("error", err.message));
  }, []);

  async function guardar(evento) {
    evento.preventDefault();
    try {
      await api("/auth/preferencias", { method: "PUT", body: { plantilla_predeterminada: plantilla } });
      guardarPlantilla(plantilla);
      onAviso("ok", "Preferencias guardadas.");
    } catch (err) {
      onAviso("error", err.message);
    }
  }

  return (
    <div className="space-y-6">
      <Tarjeta titulo="Plantilla predeterminada" icono={SlidersHorizontal} descripcion="Se usa al crear una planeación nueva. Puede cambiarla en la Galería de plantillas.">
        <form onSubmit={guardar} className="flex flex-wrap items-end gap-3">
          <Campo etiqueta="Plantilla">
            <select className={`${campo} w-64`} value={plantilla} onChange={(e) => setPlantilla(e.target.value)}>
              {PLANTILLAS.map(([valor, texto]) => (
                <option key={valor} value={valor}>{texto}</option>
              ))}
            </select>
          </Campo>
          <button type="submit" className={boton}>Guardar preferencia</button>
        </form>
      </Tarjeta>
    </div>
  );
}
