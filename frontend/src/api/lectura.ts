type Lectura = { data: unknown; isError: boolean; isPaused: boolean; dataUpdatedAt: number };

/** Los datos que se veían al fallar una lectura, con su hora. Fuera del componente: salir de la
 * pantalla y volver no los pone al día. */
const fallidas = new WeakMap<object, number>();

/** Si lo que se ve quedó sin actualizar, porque la última lectura falló o, sin conexión, está en
 * pausa. Sigue así hasta que llegan datos: al volver la red, la pausa termina antes. */
export function useSinActualizar({ data, isError, isPaused, dataUpdatedAt }: Lectura): boolean {
  if (typeof data !== "object" || data === null) {
    return false;
  }
  if (isError || isPaused) {
    fallidas.set(data, dataUpdatedAt);
  }
  // Una lectura que llega cambia la hora, aunque traiga lo mismo.
  return fallidas.get(data) === dataUpdatedAt;
}
