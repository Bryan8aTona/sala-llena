import { Link } from "react-router";
import { useEventos } from "../../api/eventos";
import { EstadoEvento } from "../../componentes/EstadoEvento";
import { formatearFecha, formatearMonto } from "../../lib/formato";
import estilos from "./Eventos.module.css";

/** La lista de eventos de la cuenta, con su estado y sus fechas en hora de Ciudad de México. */
export function Eventos() {
  const eventos = useEventos();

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
      {eventos.data && eventos.data.length > 0 && (
        <ul className={estilos.lista}>
          {eventos.data.map((evento) => (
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
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
