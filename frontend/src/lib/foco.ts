import { useEffect, useRef } from "react";

/** Un aviso toma el foco al aparecer para quedar a la vista: la pantalla puede estar desplazada. El
 * elemento necesita `tabIndex={-1}`. */
export function useFocoAlAparecer<T extends HTMLElement>() {
  const caja = useRef<T>(null);
  useEffect(() => caja.current?.focus(), []);
  return caja;
}
