import { useFocoAlAparecer } from "../lib/foco";
import estilos from "./SinConexion.module.css";

/** Lo que dice el botón mientras su guardado está en pausa: todavía no se envía. */
export const ESPERANDO_CONEXION = "Esperando conexión…";

/** Un guardado en pausa por falta de red saldrá solo al volver. Lo pendiente vive en memoria: por
 * eso pide no cerrar la página, y nunca recargarla. */
export function SinConexion() {
  const caja = useFocoAlAparecer<HTMLParagraphElement>();

  return (
    <p className={estilos.aviso} role="alert" tabIndex={-1} ref={caja}>
      No hay conexión. Enviaremos tus cambios cuando vuelva; no cierres la página.
    </p>
  );
}

/** Para quien vuelve a la pantalla con un guardado sin terminar: si va en camino o si espera red. */
export function GuardadoEnCurso({ enPausa, children }: { enPausa: boolean; children: string }) {
  return enPausa ? <SinConexion /> : <p role="status">{children}</p>;
}
