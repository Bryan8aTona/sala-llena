import { type FormEvent, useEffect, useState } from "react";
import type { ErrorApi } from "../../api/errores";
import type { CrearEvento, Evento } from "../../api/eventos";
import { ESPERANDO_CONEXION, SinConexion } from "../../componentes/SinConexion";
import { aFechaLocal, entero } from "../../lib/formato";
import estilos from "./FormularioEvento.module.css";

type Valores = {
  nombre: string;
  descripcion: string;
  precio_base: string;
  inicio: string;
  cierre_apartados: string;
  max_por_apartado: string;
  vigencia_horas: string;
  prorroga_horas: string;
  pregunta_nota: string;
};
type Campo = keyof Valores;

// Los valores por defecto son los del servidor (spec 0002); aquí solo se muestran.
const NUEVO: Valores = {
  nombre: "",
  descripcion: "",
  precio_base: "",
  inicio: "",
  cierre_apartados: "",
  max_por_apartado: "6",
  vigencia_horas: "24",
  prorroga_horas: "48",
  pregunta_nota: "",
};

const ORDEN: Campo[] = [
  "nombre",
  "descripcion",
  "precio_base",
  "inicio",
  "cierre_apartados",
  "max_por_apartado",
  "vigencia_horas",
  "prorroga_horas",
  "pregunta_nota",
];

function desde(evento?: Evento): Valores {
  if (!evento) {
    return NUEVO;
  }
  return {
    nombre: evento.nombre,
    descripcion: evento.descripcion,
    precio_base: evento.precio_base,
    inicio: evento.inicio ? aFechaLocal(evento.inicio) : "",
    cierre_apartados: evento.cierre_apartados ? aFechaLocal(evento.cierre_apartados) : "",
    max_por_apartado: String(evento.max_por_apartado),
    vigencia_horas: String(evento.vigencia_horas),
    prorroga_horas: String(evento.prorroga_horas),
    pregunta_nota: evento.pregunta_nota,
  };
}

function aCuerpo(v: Valores): CrearEvento {
  return {
    nombre: v.nombre,
    descripcion: v.descripcion,
    precio_base: v.precio_base,
    // El valor del campo no lleva zona: el servidor lo lee como hora de Ciudad de México.
    inicio: v.inicio || null,
    cierre_apartados: v.cierre_apartados || null,
    max_por_apartado: entero(v.max_por_apartado),
    vigencia_horas: entero(v.vigencia_horas),
    prorroga_horas: entero(v.prorroga_horas),
    pregunta_nota: v.pregunta_nota,
  };
}

type Props = {
  /** Sin evento, crea; con evento, edita. */
  evento?: Evento;
  guardando: boolean;
  /** Sin conexión, el guardado todavía no sale. */
  enPausa: boolean;
  /** Algo más está cambiando el evento: no se puede editar ni guardar. */
  bloqueado?: boolean;
  error: ErrorApi | null;
  guardado: boolean;
  onGuardar: (cuerpo: CrearEvento) => void;
  /** Se llama al editar un campo, para quitar el aviso de guardado. */
  onCambio?: () => void;
};

/** Los datos del evento (RN-4, RN-5). El servidor valida; aquí solo se muestran sus errores. */
export function FormularioEvento({
  evento,
  guardando,
  enPausa,
  bloqueado = false,
  error,
  guardado,
  onGuardar,
  onCambio,
}: Props) {
  const [valores, setValores] = useState<Valores>(() => desde(evento));
  // RN-5: si el cierre cambió (cerrar apartados), guardar el anterior los reabriría. Se ajusta al
  // pintar, y lo escrito en los demás campos se queda.
  const [cierreVisto, setCierreVisto] = useState(evento?.cierre_apartados);
  if (evento && evento.cierre_apartados !== cierreVisto) {
    setCierreVisto(evento.cierre_apartados);
    setValores((actuales) => ({ ...actuales, cierre_apartados: desde(evento).cierre_apartados }));
  }
  const errores = error?.campos ?? {};
  const hayErrorDeCampo = ORDEN.some((campo) => errores[campo]);

  // En un efecto y no al fallar: en ese momento los campos siguen bloqueados y no reciben el foco.
  useEffect(() => {
    const primero = ORDEN.find((campo) => error?.campos[campo]);
    if (primero) {
      document.getElementById(primero)?.focus();
    }
  }, [error]);

  function cambiar(campo: Campo, valor: string) {
    setValores((actuales) => ({ ...actuales, [campo]: valor }));
    onCambio?.();
  }

  function enviar(envio: FormEvent) {
    envio.preventDefault();
    const { cierre_apartados, ...resto } = aCuerpo(valores);
    // RN-5: al editar, un cierre que nadie tocó no se manda: el del servidor puede ser más nuevo
    // (apartados ya cerrados) y este los reabriría.
    const sinTocar = evento && valores.cierre_apartados === desde(evento).cierre_apartados;
    onGuardar(sinTocar ? resto : { ...resto, cierre_apartados });
  }

  function propiedades(campo: Campo, ayuda = false) {
    const mensaje = errores[campo];
    const descritoPor = [ayuda ? `${campo}-ayuda` : null, mensaje ? `${campo}-error` : null]
      .filter(Boolean)
      .join(" ");
    return {
      id: campo,
      name: campo,
      className: estilos.entrada,
      value: valores[campo],
      onChange: (e: { target: { value: string } }) => cambiar(campo, e.target.value),
      "aria-invalid": mensaje ? true : undefined,
      "aria-describedby": descritoPor || undefined,
    };
  }

  function mensaje(campo: Campo) {
    return errores[campo] ? (
      <p className={estilos.errorCampo} id={`${campo}-error`}>
        {errores[campo]}
      </p>
    ) : null;
  }

  function ayuda(campo: Campo, texto: string) {
    return (
      <p className={estilos.ayuda} id={`${campo}-ayuda`}>
        {texto}
      </p>
    );
  }

  return (
    <form className={estilos.formulario} onSubmit={enviar} noValidate>
      {/* Lo escrito mientras se guarda no se envía, y el aviso lo daría por guardado. */}
      <fieldset className={estilos.campos} disabled={guardando || bloqueado}>
        <div className={estilos.campo}>
          <label htmlFor="nombre">Nombre del evento</label>
          <input {...propiedades("nombre")} autoComplete="off" />
          {mensaje("nombre")}
        </div>
        <div className={estilos.campo}>
          <label htmlFor="descripcion">Descripción (opcional)</label>
          <textarea {...propiedades("descripcion")} rows={4} />
          {mensaje("descripcion")}
        </div>
        <div className={estilos.campo}>
          <label htmlFor="precio_base">Precio base (MXN)</label>
          <input {...propiedades("precio_base", true)} inputMode="decimal" autoComplete="off" />
          {ayuda("precio_base", "Por ejemplo: 150.00. Cada lugar puede tener su propio precio.")}
          {mensaje("precio_base")}
        </div>
        <div className={estilos.campo}>
          <label htmlFor="inicio">Inicio</label>
          <input {...propiedades("inicio", true)} type="datetime-local" />
          {ayuda("inicio", "Hora de la Ciudad de México. La necesitas para publicar.")}
          {mensaje("inicio")}
        </div>
        <div className={estilos.campo}>
          <label htmlFor="cierre_apartados">Cierre de apartados (opcional)</label>
          <input {...propiedades("cierre_apartados", true)} type="datetime-local" />
          {ayuda("cierre_apartados", "Si lo dejas vacío, los apartados cierran al inicio.")}
          {mensaje("cierre_apartados")}
        </div>
        <div className={estilos.campo}>
          <label htmlFor="max_por_apartado">Máximo de lugares por apartado</label>
          <input {...propiedades("max_por_apartado")} inputMode="numeric" autoComplete="off" />
          {mensaje("max_por_apartado")}
        </div>
        <div className={estilos.campo}>
          <label htmlFor="vigencia_horas">Horas para transferir</label>
          <input {...propiedades("vigencia_horas", true)} inputMode="numeric" autoComplete="off" />
          {ayuda("vigencia_horas", "Tiempo que tiene quien aparta para pagar antes de que venza.")}
          {mensaje("vigencia_horas")}
        </div>
        <div className={estilos.campo}>
          <label htmlFor="prorroga_horas">Horas de prórroga</label>
          <input {...propiedades("prorroga_horas", true)} inputMode="numeric" autoComplete="off" />
          {ayuda("prorroga_horas", "Tiempo extra cuando avisan que ya transfirieron.")}
          {mensaje("prorroga_horas")}
        </div>
        <div className={estilos.campo}>
          <label htmlFor="pregunta_nota">Pregunta para quien aparta (opcional)</label>
          <input {...propiedades("pregunta_nota")} autoComplete="off" />
          {mensaje("pregunta_nota")}
        </div>
        {error && !hayErrorDeCampo && (
          <p className={estilos.error} role="alert">
            {error.message}
          </p>
        )}
        {guardado && (
          <p className={estilos.aviso} role="status">
            Guardamos los cambios.
          </p>
        )}
        {enPausa && <SinConexion />}
        <button className={estilos.boton} type="submit" disabled={guardando || bloqueado}>
          {enPausa ? ESPERANDO_CONEXION : guardando ? "Guardando…" : "Guardar"}
        </button>
      </fieldset>
    </form>
  );
}
