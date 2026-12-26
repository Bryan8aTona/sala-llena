import { useEffect, useRef } from "react";
import estilos from "./Confirmacion.module.css";

type Props = {
  pregunta: string;
  si: string;
  no: string;
  onSi: () => void;
  onNo: () => void;
  /** Mientras se guarda otra cosa no se puede confirmar. */
  bloqueado?: boolean;
};

/** Confirmación en el mismo lugar, antes de algo que no se deshace (RNF-11). El foco empieza en
 * «no»: un Enter repetido no confirma. */
export function Confirmacion({ pregunta, si, no, onSi, onNo, bloqueado }: Props) {
  const botonNo = useRef<HTMLButtonElement>(null);
  useEffect(() => botonNo.current?.focus(), []);

  return (
    <fieldset className={estilos.caja}>
      <legend className={estilos.pregunta}>{pregunta}</legend>
      <button type="button" className={estilos.si} onClick={onSi} disabled={bloqueado}>
        {si}
      </button>
      <button type="button" className={estilos.no} onClick={onNo} ref={botonNo}>
        {no}
      </button>
    </fieldset>
  );
}
