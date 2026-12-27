import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router";
import {
  type AccionEvento,
  claveEvento,
  type Evento,
  useAccionEvento,
  useEditarEvento,
  useEvento,
} from "../../api/eventos";
import { useAviso, useGuardadoPrevio } from "../../api/guardado";
import { EstadoEvento } from "../../componentes/EstadoEvento";
import { GuardadoEnCurso, SinConexion } from "../../componentes/SinConexion";
import estilos from "./EventoDetalle.module.css";
import { FormularioEvento } from "./FormularioEvento";
import { NoEncontrada } from "./MarcoAdmin";

export function EventoDetalle() {
  const id = Number(useParams().id);
  if (!Number.isInteger(id)) {
    return <NoEncontrada />;
  }
  // Con `key`, nada de un evento pasa a otro.
  return <Carga key={id} id={id} />;
}

function Carga({ id }: { id: number }) {
  const evento = useEvento(id);
  const previo = useGuardadoPrevio(claveEvento(id));

  // Un formulario ahora saldría con lo anterior, y guardarlo revertiría el cambio.
  if (previo.estado === "pending") {
    return (
      <GuardadoEnCurso enPausa={previo.enPausa}>Guardando los cambios del evento…</GuardadoEnCurso>
    );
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
  return <Contenido evento={evento.data} avisar={previo.avisar} />;
}

const AVISOS: Record<AccionEvento, string> = {
  publicar: "Publicaste el evento.",
  pausar: "Pausaste el evento.",
  reanudar: "Reanudaste el evento.",
  cerrar: "Cerraste los apartados.",
};

function Contenido({ evento, avisar }: { evento: Evento; avisar?: () => void }) {
  const editar = useEditarEvento(evento.id);
  const accion = useAccionEvento(evento.id);
  const [guardado, setGuardado] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const [sinConfirmar, setSinConfirmar] = useState(useAviso(avisar));
  // Lo dice «Duplicar» al navegar; con fecha ya puesta no hace falta.
  const ubicacion = useLocation();
  const navegar = useNavigate();
  const llegada = ubicacion.state as { duplicado?: boolean } | null;
  const [reciente, setReciente] = useState(llegada?.duplicado === true && !evento.inicio);
  // Se consume al llegar: si no, «Atrás» o recargar traerían el aviso de nuevo.
  useEffect(() => {
    if (llegada?.duplicado) {
      navegar(ubicacion.pathname, { replace: true, state: null });
    }
  }, [llegada, ubicacion.pathname, navegar]);

  function ejecutar(nombre: AccionEvento) {
    setReciente(false);
    setAviso(null);
    setSinConfirmar(false);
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
      disabled={accion.isPending || editar.isPending}
    >
      {texto}
    </button>
  );

  return (
    <section className={estilos.pagina}>
      {reciente && <AvisoDuplicado />}
      <h1>{evento.nombre}</h1>
      <p>
        <EstadoEvento evento={evento} />
      </p>
      {sinConfirmar && (
        <p className={estilos.error} role="alert">
          No pudimos confirmar tus últimos cambios. Revisa los datos antes de guardar.
        </p>
      )}
      <Link className="enlace-tactil" to={`/admin/eventos/${evento.id}/lugares`}>
        Configurar lugares
      </Link>
      <Link className="enlace-tactil" to={`/admin/eventos/${evento.id}/ventas`}>
        Ventas manuales
      </Link>
      <Link className="enlace-tactil" to={`/admin/eventos/${evento.id}/gastos`}>
        Gastos
      </Link>
      <div className={estilos.acciones}>
        {evento.estado === "borrador" && boton("publicar", "Publicar")}
        {evento.estado === "publicado" && boton("pausar", "Pausar")}
        {evento.estado === "pausado" && boton("reanudar", "Reanudar")}
        {/* El servidor decide si hay algo que cerrar; en pausa responde sin cambios. */}
        {(evento.apartados_abiertos || evento.estado === "pausado") &&
          boton("cerrar", "Cerrar apartados")}
      </div>
      {accion.isPaused && <SinConexion />}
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
        enPausa={editar.isPaused}
        bloqueado={accion.isPending}
        error={editar.error}
        guardado={guardado}
        onCambio={() => {
          setReciente(false);
          setGuardado(false);
          setAviso(null);
          accion.reset();
        }}
        onGuardar={(cuerpo) => {
          setReciente(false);
          setGuardado(false);
          setAviso(null);
          setSinConfirmar(false);
          accion.reset();
          editar.mutate(cuerpo, { onSuccess: () => setGuardado(true) });
        }}
      />
    </section>
  );
}

/** El nombre es el del original: esto dice cuál se está viendo. Toma el foco, así queda a la vista
 * aunque la lista estuviera desplazada, y los lectores de pantalla lo leen. */
function AvisoDuplicado() {
  const caja = useRef<HTMLParagraphElement>(null);
  useEffect(() => caja.current?.focus(), []);

  return (
    <p className={estilos.aviso} role="status" tabIndex={-1} ref={caja}>
      Este es tu evento duplicado. Ponle fecha de inicio y revisa sus datos antes de publicarlo.
    </p>
  );
}
