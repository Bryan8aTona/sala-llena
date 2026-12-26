import { useState } from "react";

type Lectura = { isError: boolean; isPaused: boolean; dataUpdatedAt: number };

/** Si lo que se ve quedó sin actualizar, porque la última lectura falló o, sin conexión, está en
 * pausa. Sigue así hasta que llegan datos: al volver la red, la pausa termina antes. */
export function useSinActualizar({ isError, isPaused, dataUpdatedAt }: Lectura): boolean {
  const fallo = isError || isPaused;
  /** De cuándo son los datos que se veían al fallar. */
  const [desde, setDesde] = useState<number | null>(null);
  if (fallo && desde !== dataUpdatedAt) {
    setDesde(dataUpdatedAt);
  }
  return fallo || desde === dataUpdatedAt;
}
