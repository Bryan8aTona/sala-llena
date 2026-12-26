import { onlineManager } from "@tanstack/react-query";
import { useSyncExternalStore } from "react";

type Lectura = { data: unknown; isError: boolean; isPaused: boolean; dataUpdatedAt: number };

/** Por qué se ve lo anterior: sin conexión solo queda esperar; con ella, recargar. */
export type Motivo = "sin-conexion" | "error";

/** Los datos que se veían al fallar una lectura. Fuera del componente: salir de la pantalla y
 * volver no los pone al día. */
const fallidas = new WeakMap<object, { hora: number; motivo: Motivo }>();

const seguirConexion = (avisar: () => void) => onlineManager.subscribe(avisar);
const hayConexion = () => onlineManager.isOnline();

/** Si lo que se ve quedó sin actualizar, porque la última lectura falló o, sin conexión, está en
 * pausa, y por qué. Sigue así hasta que llegan datos: al volver la red, la pausa termina antes. */
export function useSinActualizar(lectura: Lectura): Motivo | undefined {
  const { data, isError, isPaused, dataUpdatedAt } = lectura;
  const enLinea = useSyncExternalStore(seguirConexion, hayConexion);
  if (typeof data !== "object" || data === null) {
    return undefined;
  }
  // Una lectura que llega cambia la hora, aunque traiga lo mismo.
  const previa = fallidas.get(data);
  const marcada = previa?.hora === dataUpdatedAt ? previa : undefined;
  if (!marcada && !isError && !isPaused) {
    return undefined;
  }
  // Con conexión y sin error, la lectura va en camino: el motivo no cambia.
  const motivo = !enLinea ? "sin-conexion" : isError ? "error" : (marcada?.motivo ?? "error");
  fallidas.set(data, { hora: dataUpdatedAt, motivo });
  return motivo;
}
