// Vista previa de una plantilla. Usa el mismo catálogo que el backend (colores, tipografías,
// encabezado, tablas, numeración y pie), así la vista previa coincide con el DOCX y el PDF.

export const FUENTES = {
  Arial: "Arial, Helvetica, sans-serif",
  Calibri: "Calibri, Carlito, Arial, sans-serif",
  Cambria: "Cambria, Georgia, serif",
  "Segoe UI": "'Segoe UI', Arial, sans-serif",
  "Trebuchet MS": "'Trebuchet MS', Arial, sans-serif",
  "Times New Roman": "'Times New Roman', Times, serif",
};

function Barra({ ancho = "100%", alto = 6, color = "#e5e7eb" }) {
  return <div style={{ width: ancho, height: alto, background: color, borderRadius: 3, marginBottom: 5 }} />;
}

export default function PlantillaPreview({ plantilla, compacta = false }) {
  const { color: c, encabezado, tabla, numerar_secciones: numerar, numerar_paginas: paginas, fuente_docx: fuente } = plantilla;
  const familia = FUENTES[fuente] || "Arial, sans-serif";
  const escala = compacta ? 0.75 : 1;
  const margen = Math.round(plantilla.margen * 12 * escala);
  const interlineado = { amplio: 1.8, normal: 1.4, compacto: 1.1 }[plantilla.espaciado] || 1.4;

  const titulo = "Fracciones equivalentes";
  let encabezadoEstilo = { fontWeight: 700, fontSize: 16 * escala, color: `#${c.principal}`, marginBottom: 10 };
  let encabezadoNodo;
  if (encabezado === "banda") {
    encabezadoNodo = (
      <div style={{ background: `#${c.principal}`, padding: `${6 * escala}px ${10 * escala}px`, borderRadius: 4, marginBottom: 12, ...encabezadoEstilo, color: "#fff" }}>
        {titulo}
      </div>
    );
  } else if (encabezado === "tarjeta") {
    encabezadoNodo = (
      <div style={{ background: `#${c.suave}`, padding: `${6 * escala}px ${10 * escala}px`, borderLeft: `4px solid #${c.acento}`, borderRadius: 6, marginBottom: 12, ...encabezadoEstilo }}>
        {titulo}
      </div>
    );
  } else if (encabezado === "linea") {
    encabezadoNodo = (
      <div style={{ borderBottom: `2px solid #${c.acento}`, paddingBottom: 4, marginBottom: 12, ...encabezadoEstilo }}>{titulo}</div>
    );
  } else {
    encabezadoNodo = <div style={{ marginBottom: 12, ...encabezadoEstilo }}>{titulo}</div>;
  }

  const estiloCelda = (indice, columna) => {
    const base = { border: "1px solid #d1d5db", padding: `${3 * escala}px ${5 * escala}px`, verticalAlign: "top" };
    if (tabla === "solida" && indice === 0) return { ...base, background: `#${c.principal}`, color: "#fff", fontWeight: 600 };
    if (tabla === "rejilla") return { ...base, border: "1px solid #000", background: columna === 0 && indice > 0 ? "#f2f2f2" : undefined };
    if (tabla === "rayas") return { ...base, border: "none", borderBottom: "1px solid #d1d5db", background: indice === 0 ? `#${c.suave}` : undefined };
    if (tabla === "tarjeta") return { ...base, border: "none", background: `#${c.suave}`, borderBottom: "4px solid #fff" };
    return base;
  };
  const filasTabla = [["Institución", "Escuela Demo"], ["Asignatura", "Matemáticas"], ["Grupo", "2A"]];

  return (
    <div
      style={{
        background: "#fff",
        color: `#${c.texto}`,
        fontFamily: familia,
        fontSize: 11 * escala,
        lineHeight: interlineado,
        padding: margen,
        minHeight: compacta ? 150 : 300,
        boxSizing: "border-box",
        display: "flex",
        flexDirection: "column",
        position: "relative",
      }}
    >
      {encabezadoNodo}
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 10 * escala, marginBottom: 10 }}>
        <tbody>
          {filasTabla.map((fila, i) => (
            <tr key={i}>
              {fila.map((celda, j) => (
                <td key={j} style={estiloCelda(i, j)}>
                  {j === 0 ? <span style={{ fontWeight: 600 }}>{celda}</span> : celda}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p style={{ fontWeight: 700, color: `#${c.principal}`, fontSize: 12 * escala, margin: "6px 0 3px" }}>
        {numerar ? "2. " : ""}Propósito educativo
      </p>
      <Barra />
      <Barra ancho="82%" />
      <p style={{ fontWeight: 700, color: `#${c.principal}`, fontSize: 12 * escala, margin: "8px 0 3px" }}>
        {numerar ? "3. " : ""}Actividades
      </p>
      <Barra ancho="90%" />
      <div style={{ marginTop: "auto", paddingTop: 8, borderTop: `1px solid #${c.suave}`, color: `#${c.acento}`, fontSize: 9 * escala, textAlign: "center" }}>
        Generado con Copiloto Pedagógico. Revise el contenido antes de usarlo.
        {paginas && <div>Página 1</div>}
      </div>
    </div>
  );
}
