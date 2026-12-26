// Formato de montos y fechas para la interfaz. No decide nada: solo muestra (RNF-8, RNF-9).

const ZONA = "America/Mexico_City";

const CON_ZONA = /(Z|[+-]\d{2}:?\d{2})$/i;
const DECIMAL = /^(-)?(\d+)(?:\.(\d+))?$/;

/**
 * Da formato `$1,234.00` a un monto decimal que llega como texto desde la API.
 * Trabaja con enteros BigInt, sin aritmética de punto flotante (RNF-8).
 * Redondea a dos cifras hacia arriba en la mitad (0.005 → 0.01).
 */
export function formatearMonto(monto: string): string {
  const coincidencia = DECIMAL.exec(monto.trim());
  if (!coincidencia) throw new Error(`Monto inválido: "${monto}"`);
  const [, signo, enteros, fraccion = ""] = coincidencia;

  const centavos = BigInt(enteros + fraccion.slice(0, 2).padEnd(2, "0"));
  const redondeo = fraccion.length > 2 && fraccion.charAt(2) >= "5" ? 1n : 0n;
  const total = centavos + redondeo;

  const pesos = (total / 100n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const centavos_texto = (total % 100n).toString().padStart(2, "0");
  return `${signo && total > 0n ? "-" : ""}$${pesos}.${centavos_texto}`;
}

const opcionesFecha: Intl.DateTimeFormatOptions = {
  timeZone: ZONA,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
};

/**
 * Muestra una fecha (ISO en UTC o `Date`) como `14/07/2026, 20:30` en la hora de
 * Ciudad de México, sin importar la zona del dispositivo (RNF-9).
 */
export function formatearFecha(fecha: string | Date): string {
  // Sin Z ni desfase, Date lo leería en la zona del dispositivo y el instante cambiaría.
  if (typeof fecha === "string" && !CON_ZONA.test(fecha)) {
    throw new Error(`Fecha sin zona horaria: "${fecha}"`);
  }
  const instante = typeof fecha === "string" ? new Date(fecha) : fecha;
  if (Number.isNaN(instante.getTime())) throw new Error(`Fecha inválida: "${fecha}"`);
  const campos = Object.fromEntries(
    new Intl.DateTimeFormat("es-MX", opcionesFecha)
      .formatToParts(instante)
      .map((x) => [x.type, x.value]),
  );
  return `${campos.day}/${campos.month}/${campos.year}, ${campos.hour}:${campos.minute}`;
}

/**
 * Pasa una fecha ISO con zona al valor de un `<input type="datetime-local">`
 * (`2026-07-14T20:30`) en la hora de Ciudad de México, sin usar la zona del dispositivo.
 * El servidor lee ese mismo valor, sin zona, como hora de Ciudad de México.
 */
export function aFechaLocal(fecha: string): string {
  if (!CON_ZONA.test(fecha)) throw new Error(`Fecha sin zona horaria: "${fecha}"`);
  const instante = new Date(fecha);
  if (Number.isNaN(instante.getTime())) throw new Error(`Fecha inválida: "${fecha}"`);
  const campos = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", opcionesFecha)
      .formatToParts(instante)
      .map((x) => [x.type, x.value]),
  );
  return `${campos.year}-${campos.month}-${campos.day}T${campos.hour}:${campos.minute}`;
}

/** `K7Q4RT` se muestra `K7Q-4RT` (RN-19). */
export function formatearReferencia(referencia: string): string {
  return `${referencia.slice(0, 3)}-${referencia.slice(3)}`;
}

/** Un texto que no es entero se manda tal cual: el servidor dice qué corregir. */
export function entero(texto: string): number {
  const limpio = texto.trim();
  return (/^\d+$/.test(limpio) ? Number(limpio) : texto) as number;
}
