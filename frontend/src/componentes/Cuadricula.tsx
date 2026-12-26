import { memo } from "react";
import { clave } from "../lib/cuadricula";
import estilos from "./Cuadricula.module.css";

export type CeldaVista = {
  etiqueta: string;
  ocupado: boolean;
  /** Segunda línea, p. ej. el precio propio. */
  detalle?: string;
  error?: boolean;
};

type Props = {
  filas: number;
  columnas: number;
  /** Por `clave(fila, columna)`; una celda que no está es pasillo. */
  celdas: ReadonlyMap<string, CeldaVista>;
  elegidas: ReadonlySet<string>;
  /** Al editar se pueden elegir también los pasillos y los ocupados. */
  edicion?: boolean;
  /** Debe ser estable: con 2,500 celdas solo se repintan las que cambian. */
  onElegir: (fila: number, columna: number) => void;
};

/** La cuadrícula de lugares (RN-9), desplazable dentro de su caja (RNF-4). */
export function Cuadricula({ filas, columnas, celdas, elegidas, edicion, onElegir }: Props) {
  const posiciones = [];
  for (let fila = 0; fila < filas; fila += 1) {
    for (let columna = 0; columna < columnas; columna += 1) {
      const llave = clave(fila, columna);
      const celda = celdas.get(llave);
      posiciones.push(
        <Posicion
          key={llave}
          fila={fila}
          columna={columna}
          pasillo={!celda}
          etiqueta={celda?.etiqueta ?? ""}
          ocupado={celda?.ocupado ?? false}
          detalle={celda?.detalle}
          error={celda?.error ?? false}
          elegida={elegidas.has(llave)}
          edicion={edicion ?? false}
          onElegir={onElegir}
        />,
      );
    }
  }
  return (
    <section className={estilos.caja} aria-label="Cuadrícula de lugares">
      <div className={estilos.cuadricula} style={{ "--columnas": columnas } as object}>
        {posiciones}
      </div>
    </section>
  );
}

type PropsPosicion = {
  fila: number;
  columna: number;
  pasillo: boolean;
  etiqueta: string;
  ocupado: boolean;
  detalle?: string;
  error: boolean;
  elegida: boolean;
  edicion: boolean;
  onElegir: (fila: number, columna: number) => void;
};

// El estado nunca se distingue solo por color (RNF-5): marca, borde y nombre accesible.
const Posicion = memo(function Posicion(p: PropsPosicion) {
  if (p.pasillo && !p.edicion) {
    return <span aria-hidden="true" />;
  }
  const nombre = p.pasillo
    ? [`Pasillo, fila ${p.fila + 1}, columna ${p.columna + 1}`]
    : [p.etiqueta || "Sin etiqueta", p.ocupado ? "ocupado" : "libre"];
  if (p.elegida) nombre.push("elegido");
  if (p.detalle) nombre.push(p.detalle);
  if (p.error) nombre.push("con error");

  const clases = [
    estilos.celda,
    p.pasillo && estilos.pasillo,
    p.ocupado && estilos.ocupado,
    p.elegida && estilos.elegida,
    p.error && estilos.conError,
  ];
  return (
    <button
      type="button"
      className={clases.filter(Boolean).join(" ")}
      aria-label={nombre.join(", ")}
      aria-pressed={p.elegida}
      disabled={p.ocupado && !p.edicion && !p.elegida}
      onClick={() => p.onElegir(p.fila, p.columna)}
    >
      {(p.elegida || p.ocupado || p.error) && (
        <span aria-hidden="true">
          {p.elegida && "✓"}
          {p.ocupado && "✕"}
          {p.error && "!"}
        </span>
      )}
      {!p.pasillo && <span>{p.etiqueta}</span>}
      {p.detalle && <span className={estilos.detalle}>{p.detalle}</span>}
    </button>
  );
});
