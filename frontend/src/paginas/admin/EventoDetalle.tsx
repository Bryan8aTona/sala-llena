import { useState } from "react";
import { Link, useParams } from "react-router";
import {
  type AccionEvento,
  type Evento,
  useAccionEvento,
  useEditarEvento,
  useEvento,
} from "../../api/eventos";
import { EstadoEvento } from "../../componentes/EstadoEvento";
import estilos from "./EventoDetalle.module.css";
import { FormularioEvento } from "./FormularioEvento";
import { NoEncontrada } from "./MarcoAdmin";

export function EventoDetalle() {
  const id = Number(useParams().id);
  const evento = useEvento(id, Number.isInteger(id));

  if (!Number.isInteger(id)) {
    return <NoEncontrada />;
  }
  if (evento.isPending) {
    return <p role="status">Cargando…</p>;
  }
  if (evento.data === undefined) {
    return <p role="alert">{evento.error?.message}</p>;
  }
  if (evento.data === null) {
    return <NoEncontrada />;
  }
  return <Contenido evento={evento.data} />;
}

const AVISOS: Record<AccionEvento, string> = {
  publicar: "Publicaste el evento.",
  pausar: "Pausaste el evento.",
  reanudar: "Reanudaste el evento.",
  cerrar: "Cerraste los apartados.",
};

function Contenido({ evento }: { evento: Evento }) {
  const editar = useEditarEvento(evento.id);
  const accion = useAccionEvento(evento.id);
  const [guardado, setGuardado] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);

  function ejecutar(nombre: AccionEvento) {
    setAviso(null);
    accion.mutate(nombre, {
      onSuccess: (nuevo) => {
        // Si el cierre no se movió, los apartados ya estaban cerrados.
        const igual = nombre === "cerrar" && nuevo.cierre_apartados === evento.cierre_apartados;
        setAviso(igual ? "Los apartados ya estaban cerrados." : AVISOS[nombre]);
      },
    });
  }

  function irAlInicio() {
    document.getElementById("inicio")?.focus();
  }

  const faltantes = accion.error?.status === 400 ? accion.error.campos : {};
  const hayFaltantes = Object.keys(faltantes).length > 0;
  const boton = (nombre: AccionEvento, texto: string) => (
    <button
      className={estilos.boton}
      type="button"
      onClick={() => ejecutar(nombre)}
      disabled={accion.isPending}
    >
      {texto}
    </button>
  );

  return (
    <section className={estilos.pagina}>
      <h1>{evento.nombre}</h1>
      <p>
        <EstadoEvento evento={evento} />
      </p>
      <Link className="enlace-tactil" to={`/admin/eventos/${evento.id}/lugares`}>
        Configurar lugares
      </Link>
      <div className={estilos.acciones}>
        {evento.estado === "borrador" && boton("publicar", "Publicar")}
        {evento.estado === "publicado" && boton("pausar", "Pausar")}
        {evento.estado === "pausado" && boton("reanudar", "Reanudar")}
        {/* El servidor decide si hay algo que cerrar; en pausa responde sin cambios. */}
        {(evento.apartados_abiertos || evento.estado === "pausado") &&
          boton("cerrar", "Cerrar apartados")}
      </div>
      {hayFaltantes && (
        <div className={estilos.error} role="alert">
          <p>Para publicar te falta:</p>
          <ul>
            {faltantes.inicio && (
              <li>
                <button className={estilos.enlace} type="button" onClick={irAlInicio}>
                  {faltantes.inicio}
                </button>
              </li>
            )}
            {faltantes.lugares && (
              <li>
                <Link to={`/admin/eventos/${evento.id}/lugares`}>{faltantes.lugares}</Link>
              </li>
            )}
            {faltantes.datos_cobro && (
              <li>
                <Link to="/admin/datos-cobro">{faltantes.datos_cobro}</Link>
              </li>
            )}
          </ul>
        </div>
      )}
      {accion.error && !hayFaltantes && (
        <p className={estilos.error} role="alert">
          {accion.error.message}
        </p>
      )}
      {aviso && (
        <p className={estilos.aviso} role="status">
          {aviso}
        </p>
      )}
      <h2>Datos del evento</h2>
      <FormularioEvento
        evento={evento}
        guardando={editar.isPending}
        error={editar.error}
        guardado={guardado}
        onCambio={() => {
          setGuardado(false);
          setAviso(null);
          accion.reset();
        }}
        onGuardar={(cuerpo, alFallar) => {
          setGuardado(false);
          setAviso(null);
          accion.reset();
          editar.mutate(cuerpo, { onSuccess: () => setGuardado(true), onError: alFallar });
        }}
      />
    </section>
  );
}
