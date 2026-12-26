/** Un UUID v4 por intento. Sin `crypto.randomUUID`, que solo existe en contextos seguros: por HTTP
 * en la red local la pantalla no abriría. */
export function nuevaClave(): string {
  const hex = Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte, i) => {
    // Los bits que dicen la versión (4) y la variante del UUID.
    const valor = i === 6 ? (byte & 0x0f) | 0x40 : i === 8 ? (byte & 0x3f) | 0x80 : byte;
    return valor.toString(16).padStart(2, "0");
  }).join("");
  return hex.replace(/^(.{8})(.{4})(.{4})(.{4})/, "$1-$2-$3-$4-");
}
