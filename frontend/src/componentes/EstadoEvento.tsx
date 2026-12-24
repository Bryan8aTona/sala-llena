import type { Evento } from "../api/eventos";
import estilos from "./EstadoEvento.module.css";

const ETIQUETAS = { borrador: "Borrador", publicado: "Publicado", pausado: "En pausa" } as const;

/** El estado del evento en texto, nunca solo con color (RNF-5). Los apartados vienen del servidor. */
export function EstadoEvento({ evento }: { evento: Evento }) {
  return (
    <span className={estilos.estado}>
      <span className={`${estilos.etiqueta} ${estilos[evento.estado]}`}>
        {ETIQUETAS[evento.estado]}
      </span>
      {evento.estado === "publicado" && (
        <span className={estilos.apartados}>
          {evento.apartados_abiertos ? "Apartados abiertos" : "Apartados cerrados"}
        </span>
      )}
    </span>
  );
}
