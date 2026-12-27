import { Link, useNavigate } from "react-router";
import type { ErrorApi } from "../../api/errores";
import { claveDuplicar, type Evento, useDuplicarEvento, useEventos } from "../../api/eventos";
import { esDudoso, useAviso, useGuardadoPrevio } from "../../api/guardado";
import { type Motivo, useSinActualizar } from "../../api/lectura";
import { EstadoEvento } from "../../componentes/EstadoEvento";
import { ESPERANDO_CONEXION, GuardadoEnCurso, SinConexion } from "../../componentes/SinConexion";
import { useFocoAlAparecer } from "../../lib/foco";
import { formatearFecha, formatearMonto } from "../../lib/formato";
import estilos from "./Eventos.module.css";

/** Lo que se sabe de un duplicado enviado en una visita anterior a la lista. */
type Previo = ReturnType<typeof useGuardadoPrevio<Evento>>;

/** La lista de eventos de la cuenta, con su estado y sus fechas en hora de Ciudad de México. */
export function Eventos() {
  const eventos = useEventos();
  const sinActualizar = useSinActualizar(eventos);
  const previo = useGuardadoPrevio<Evento>(claveDuplicar);

  return (
    <section className={estilos.seccion}>
      <Link className={`enlace-tactil ${estilos.crear}`} to="/admin/eventos/nuevo">
        Crear evento
      </Link>
      {eventos.isPending && <p role="status">Cargando…</p>}
      {eventos.isError && eventos.data === undefined && (
        <p className={estilos.error} role="alert">
          {eventos.error.message}
        </p>
      )}
      {eventos.data?.length === 0 && <p>Aún no tienes eventos.</p>}
      {/* Aquí y no en la lista: sin conexión, puede que la lista no cargue. */}
      {previo.estado === "pending" && (
        <GuardadoEnCurso enPausa={previo.enPausa}>Duplicando tu evento…</GuardadoEnCurso>
      )}
      {eventos.data && eventos.data.length > 0 && (
        <Lista eventos={eventos.data} sinActualizar={sinActualizar} previo={previo} />
      )}
    </section>
  );
}

function mensajeDeFallo(error: ErrorApi | undefined, sinActualizar: Motivo | undefined): string {
  if (error && !esDudoso(error)) {
    return error.message;
  }
  if (sinActualizar === "sin-conexion") {
    return "No hay conexión. Cuando vuelva, revisa si ya hay un borrador nuevo antes de intentarlo otra vez.";
  }
  if (sinActualizar === "error") {
    return "No pudimos confirmar si se duplicó ni actualizar tus eventos. Recarga la página antes de intentarlo otra vez.";
  }
  return "No pudimos confirmar si se duplicó. Busca un borrador nuevo sin fecha en tus eventos antes de intentarlo otra vez.";
}

/** Arriba de la lista no se ve de qué botón vino: el mensaje del servidor solo no diría qué
 * falló. Los dudosos ya lo dicen. */
function mensajeDeFalloPrevio(error: ErrorApi | undefined, sinActualizar: Motivo | undefined) {
  const mensaje = mensajeDeFallo(error, sinActualizar);
  return error && !esDudoso(error) ? `No pudimos duplicar tu evento. ${mensaje}` : mensaje;
}

type PropsLista = { eventos: Evento[]; sinActualizar?: Motivo; previo: Previo };

/** Se monta con la lista ya leída: un fallo anterior no cuenta como avisado mientras carga. */
function Lista({ eventos, sinActualizar, previo }: PropsLista) {
  const duplicar = useDuplicarEvento();
  const navegar = useNavigate();
  const falloPrevio = useAviso(previo.avisar);
  const ocupado = duplicar.isPending || previo.estado === "pending";

  function ejecutar(id: number) {
    duplicar.mutate(id, {
      // Solo llega si la persona sigue en la lista.
      onSuccess: (nuevo) => navegar(`/admin/eventos/${nuevo.id}`, { state: { duplicado: true } }),
    });
  }

  return (
    <>
      {/* Lo de una visita anterior deja de contar al duplicar otra vez. */}
      {duplicar.isIdle && falloPrevio && (
        <Fallo mensaje={mensajeDeFalloPrevio(previo.error, sinActualizar)} />
      )}
      {duplicar.isIdle && previo.datos && <Hecho nuevo={previo.datos} />}
      <ul className={estilos.lista}>
        {eventos.map((evento) => {
          const esEste = duplicar.variables === evento.id;
          const enPausa = esEste && duplicar.isPaused;
          const enCurso = esEste && duplicar.isPending ? "Duplicando…" : "Duplicar";
          const texto = enPausa ? ESPERANDO_CONEXION : enCurso;
          return (
            <li className={estilos.tarjeta} key={evento.id}>
              <Link className={estilos.nombre} to={`/admin/eventos/${evento.id}`}>
                {evento.nombre}
              </Link>
              <EstadoEvento evento={evento} />
              <dl className={estilos.datos}>
                <dt>Inicio</dt>
                <dd>{evento.inicio ? formatearFecha(evento.inicio) : "Sin fecha"}</dd>
                <dt>Cierre de apartados</dt>
                <dd>
                  {evento.cierre_apartados
                    ? formatearFecha(evento.cierre_apartados)
                    : evento.inicio
                      ? "Al inicio"
                      : "Sin fecha"}
                </dd>
                <dt>Precio</dt>
                <dd>{formatearMonto(evento.precio_base)}</dd>
              </dl>
              {esEste && duplicar.error && (
                <Fallo mensaje={mensajeDeFallo(duplicar.error, sinActualizar)} />
              )}
              {enPausa && <SinConexion />}
              <button
                className={estilos.boton}
                type="button"
                aria-label={`${texto} ${evento.nombre}`}
                disabled={ocupado}
                onClick={() => ejecutar(evento.id)}
              >
                {texto}
              </button>
            </li>
          );
        })}
      </ul>
    </>
  );
}

/** El duplicado que terminó después de salir de la lista. */
function Hecho({ nuevo }: { nuevo: Evento }) {
  const caja = useFocoAlAparecer<HTMLDivElement>();

  return (
    <div className={estilos.aviso} role="status" tabIndex={-1} ref={caja}>
      <span>Duplicamos {nuevo.nombre}.</span>
      <Link className="enlace-tactil" to={`/admin/eventos/${nuevo.id}`} state={{ duplicado: true }}>
        Abrir el duplicado
      </Link>
    </div>
  );
}

function Fallo({ mensaje }: { mensaje: string }) {
  const caja = useFocoAlAparecer<HTMLParagraphElement>();

  return (
    <p className={estilos.error} role="alert" tabIndex={-1} ref={caja}>
      {mensaje}
    </p>
  );
}
