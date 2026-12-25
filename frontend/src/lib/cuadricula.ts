// Estado local de la cuadrícula mientras se edita. No valida reglas: el servidor decide.
import type { components } from "../api/esquema";

type Lugar = components["schemas"]["Lugar"];
export type LugarPedido = components["schemas"]["LugarPedido"];

export type Celda = {
  /** Sin `id` es un lugar nuevo. */
  id?: number;
  etiqueta: string;
  /** Lo escrito en el campo; vacío es el precio base. */
  precio: string;
  pasillo: boolean;
  ocupado: boolean;
};

/** Por celda. También guarda las que quedaron fuera al reducir, por si se vuelve a ampliar. */
export type Celdas = ReadonlyMap<string, Celda>;

export const clave = (fila: number, columna: number) => `${fila},${columna}`;

const PASILLO: Celda = { etiqueta: "", precio: "", pasillo: true, ocupado: false };

const normalizar = (etiqueta: string) => etiqueta.trim().toLowerCase();

function letras(fila: number): string {
  const ultima = String.fromCharCode(65 + (fila % 26));
  return fila < 26 ? ultima : letras(Math.floor(fila / 26) - 1) + ultima;
}

/** «A1», «B10»…; si ya está usada, el siguiente número libre de la fila (RN-9). */
export function etiquetaSugerida(fila: number, columna: number, usadas: ReadonlySet<string>) {
  let numero = columna + 1;
  while (usadas.has(normalizar(`${letras(fila)}${numero}`))) {
    numero += 1;
  }
  return `${letras(fila)}${numero}`;
}

function etiquetasUsadas(celdas: Celdas, excepto?: string): Set<string> {
  const usadas = new Set<string>();
  for (const [llave, celda] of celdas) {
    if (!celda.pasillo && llave !== excepto) {
      usadas.add(normalizar(celda.etiqueta));
    }
  }
  return usadas;
}

/** Las celdas que aún no existen dentro del tamaño nacen como lugares nuevos. */
export function completar(celdas: Celdas, filas: number, columnas: number): Celdas {
  const nuevas = new Map(celdas);
  const usadas = etiquetasUsadas(celdas);
  for (let fila = 0; fila < filas; fila += 1) {
    for (let columna = 0; columna < columnas; columna += 1) {
      if (!nuevas.has(clave(fila, columna))) {
        const etiqueta = etiquetaSugerida(fila, columna, usadas);
        usadas.add(normalizar(etiqueta));
        nuevas.set(clave(fila, columna), { ...PASILLO, etiqueta, pasillo: false });
      }
    }
  }
  return nuevas;
}

/** La cuadrícula guardada: toda celda sin lugar es pasillo. */
export function desdeLugares(lugares: readonly Lugar[], filas: number, columnas: number): Celdas {
  const celdas = new Map<string, Celda>();
  for (let fila = 0; fila < filas; fila += 1) {
    for (let columna = 0; columna < columnas; columna += 1) {
      celdas.set(clave(fila, columna), PASILLO);
    }
  }
  for (const lugar of lugares) {
    celdas.set(clave(lugar.fila, lugar.columna), {
      id: lugar.id,
      etiqueta: lugar.etiqueta,
      precio: lugar.precio ?? "",
      pasillo: false,
      ocupado: lugar.ocupado,
    });
  }
  return celdas;
}

export function conPasillo(celdas: Celdas, fila: number, columna: number, pasillo: boolean) {
  const llave = clave(fila, columna);
  const celda = celdas.get(llave) ?? PASILLO;
  let { etiqueta } = celda;
  if (!pasillo) {
    const usadas = etiquetasUsadas(celdas, llave);
    if (!etiqueta.trim() || usadas.has(normalizar(etiqueta))) {
      etiqueta = etiquetaSugerida(fila, columna, usadas);
    }
  }
  return new Map(celdas).set(llave, { ...celda, etiqueta, pasillo });
}

/** Lo que se envía, en orden de fila y columna; `claves[i]` es la celda de `lugares[i]`. */
export function aPedidos(celdas: Celdas, filas: number, columnas: number) {
  const claves: string[] = [];
  const lugares: LugarPedido[] = [];
  for (let fila = 0; fila < filas; fila += 1) {
    for (let columna = 0; columna < columnas; columna += 1) {
      const celda = celdas.get(clave(fila, columna));
      if (!celda || celda.pasillo) {
        continue;
      }
      claves.push(clave(fila, columna));
      lugares.push({
        ...(celda.id === undefined ? {} : { id: celda.id }),
        fila,
        columna,
        etiqueta: celda.etiqueta,
        precio: celda.precio.trim() || null,
      });
    }
  }
  return { claves, lugares };
}
