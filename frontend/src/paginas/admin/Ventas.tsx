import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router";
import { type Evento, useEvento } from "../../api/eventos";
import { useAviso, useGuardadoPrevio } from "../../api/guardado";
import { useSinActualizar } from "../../api/lectura";
import { type Lugares, useLugares } from "../../api/lugares";
import {
  claveAnular,
  claveVentas,
  ErrorVenta,
  type RegistrarVenta,
  useAnularVenta,
  useRefrescarVentas,
  useRegistrarVenta,
  useVentas,
  type Venta,
} from "../../api/ventas";
import { Confirmacion } from "../../componentes/Confirmacion";
import { type CeldaVista, Cuadricula } from "../../componentes/Cuadricula";
import { ESPERANDO_CONEXION, GuardadoEnCurso, SinConexion } from "../../componentes/SinConexion";
import { clave } from "../../lib/cuadricula";
import { entero, formatearFecha, formatearMonto, formatearReferencia } from "../../lib/formato";
import { nuevaClave } from "../../lib/intento";
import { NoEncontrada } from "./MarcoAdmin";
import estilos from "./Ventas.module.css";

export function Ventas() {
  const id = Number(useParams().id);
  if (!Number.isInteger(id)) {
    return <NoEncontrada />;
  }
  // Con `key`, nada de un evento pasa a otro.
  return <Carga key={id} id={id} />;
}

function Carga({ id }: { id: number }) {
  const evento = useEvento(id);
  const lugares = useLugares(id);
  const ventas = useVentas(id);
  const alVender = useGuardadoPrevio(claveVentas(id));
  const alAnular = useGuardadoPrevio(claveAnular(id));
  const ventasViejas = useSinActualizar(ventas);
  const lugaresViejos = useSinActualizar(lugares);

  // La lista y la cuadrícula saldrían sin lo que se está guardando.
  if (alVender.estado === "pending") {
    return <GuardadoEnCurso enPausa={alVender.enPausa}>Guardando la venta…</GuardadoEnCurso>;
  }
  if (alAnular.estado === "pending") {
    return <GuardadoEnCurso enPausa={alAnular.enPausa}>Anulando la venta…</GuardadoEnCurso>;
  }
  if (evento.isPending || lugares.isPending || ventas.isPending) {
    return <p role="status">Cargando…</p>;
  }
  if (evento.data === null || lugares.data === null || ventas.data === null) {
    return <NoEncontrada />;
  }
  if (evento.data === undefined || lugares.data === undefined || ventas.data === undefined) {
    const error = evento.error ?? lugares.error ?? ventas.error;
    return <p role="alert">{error?.message}</p>;
  }
  const motivos = [ventasViejas, lugaresViejos];
  return (
    <Contenido
      evento={evento.data}
      lugares={lugares.data}
      ventas={ventas.data}
      ventasLeidasEn={ventas.dataUpdatedAt}
      desactualizado={
        motivos.includes("sin-conexion")
          ? "conexion"
          : ventasViejas
            ? "ventas"
            : lugaresViejos
              ? "lugares"
              : undefined
      }
      avisarVenta={alVender.avisar}
      avisarAnulacion={alAnular.avisar}
    />
  );
}

const cuantos = (n: number) => `${n.toLocaleString("es-MX")} ${n === 1 ? "lugar" : "lugares"}`;

const detalleDe = (venta: Venta) =>
  venta.lugares.length > 0
    ? venta.lugares.map((x) => x.etiqueta).join(", ")
    : cuantos(venta.cantidad);

const TIPOS = [
  ["efectivo", "Efectivo"],
  ["cortesia", "Cortesía"],
] as const;

type Borrador = {
  tipo: RegistrarVenta["tipo"];
  nombre: string;
  telefono: string;
  cantidad: string;
  /** Los `id`: si en una celda aparece otro lugar, no queda elegido. */
  elegidos: ReadonlySet<number>;
};

const VACIO: Borrador = {
  tipo: "efectivo",
  nombre: "",
  telefono: "",
  cantidad: "",
  elegidos: new Set(),
};

/** Los campos, en el orden en que se ven. */
const ORDEN = ["lugares", "cantidad", "tipo", "nombre", "telefono"] as const;

const SIN_ACTUALIZAR = {
  ventas: "No pudimos actualizar la lista de ventas. Recarga la página antes de registrar otra.",
  lugares: "No pudimos actualizar los lugares. Recarga la página antes de registrar otra venta.",
  // Sin red no se pide recargar: se perdería lo escrito.
  conexion: "No hay conexión. Espera a que vuelva antes de registrar otra venta.",
};

type PropsContenido = {
  evento: Evento;
  lugares: Lugares;
  ventas: Venta[];
  /** Cuándo se leyó la lista, en milisegundos. */
  ventasLeidasEn: number;
  /** Qué no se pudo leer de nuevo: se ve lo anterior. */
  desactualizado?: keyof typeof SIN_ACTUALIZAR;
  avisarVenta?: () => void;
  avisarAnulacion?: () => void;
};

function Contenido(props: PropsContenido) {
  const { evento, lugares, ventas, ventasLeidasEn, desactualizado } = props;
  const { avisarVenta, avisarAnulacion } = props;
  const registrar = useRegistrarVenta(evento.id);
  const anular = useAnularVenta(evento.id);
  const refrescar = useRefrescarVentas(evento.id);
  const [borrador, setBorrador] = useState(VACIO);
  // Una por intento (RN-26): reintentar con la misma no vende dos veces. Solo cambia cuando el
  // servidor responde la venta o cuando la persona decide registrar otra.
  const [claveIntento, setClaveIntento] = useState(nuevaClave);
  const [errores, setErrores] = useState<Record<string, string>>({});
  const [marcados, setMarcados] = useState<ReadonlySet<number>>(new Set());
  /** La venta que el servidor ya tiene con esta clave y otros datos. */
  const [previa, setPrevia] = useState<{ venta: Venta; desde: number } | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [porEnfocar, setPorEnfocar] = useState<string | null>(null);
  const sinVerVenta = useAviso(avisarVenta);
  const sinVerAnulacion = useAviso(avisarAnulacion);
  const [sinConfirmar, setSinConfirmar] = useState(sinVerVenta || sinVerAnulacion);
  const guardando = registrar.isPending || anular.isPending;
  const enPausa = registrar.isPaused || anular.isPaused;
  // En pausa ya se avisa que saldrá solo, y al volver la red la lista se relee después del envío:
  // decir entonces que no hay conexión lo contradiría.
  const callarAviso = enPausa || (guardando && desactualizado === "conexion");
  const numerada = lugares.modalidad === "numerada";
  // Sin respuesta, recargar perdería la clave que permite reintentar sin vender dos veces (RN-26).
  const sinRespuesta =
    registrar.error !== null && (registrar.error.status === 0 || registrar.error.status >= 500);

  // Después de pintar: mientras se guarda, el campo está bloqueado y no toma el foco.
  useEffect(() => {
    if (porEnfocar && !guardando) {
      document.getElementById(porEnfocar)?.focus();
      setPorEnfocar(null);
    }
  }, [porEnfocar, guardando]);

  const cambiar = useCallback((cambios: Partial<Borrador>) => {
    setBorrador((actual) => ({ ...actual, ...cambios }));
    setAviso(null);
  }, []);

  const elegir = useCallback(
    (fila: number, columna: number) => {
      const lugar = lugares.lugares.find((x) => x.fila === fila && x.columna === columna);
      if (!lugar) return;
      setBorrador((actual) => {
        const elegidos = new Set(actual.elegidos);
        if (!elegidos.delete(lugar.id)) elegidos.add(lugar.id);
        return { ...actual, elegidos };
      });
      setAviso(null);
    },
    [lugares.lugares],
  );

  const vista = new Map<string, CeldaVista>();
  for (const lugar of lugares.lugares) {
    vista.set(clave(lugar.fila, lugar.columna), {
      etiqueta: lugar.etiqueta,
      ocupado: lugar.ocupado,
      detalle: lugar.precio === null ? undefined : formatearMonto(lugar.precio),
      error: marcados.has(lugar.id),
    });
  }
  const elegidos = lugares.lugares.filter((x) => borrador.elegidos.has(x.id));
  const celdasElegidas = new Set(elegidos.map((x) => clave(x.fila, x.columna)));
  const enLista = ventas.some((x) => x.id === previa?.venta.id);
  // Fuera de una lista leída después del 409, la venta ya no está vigente; fuera de una anterior,
  // no se sabe.
  const anulada =
    previa?.venta.estado === "cancelado" ||
    (previa !== null && !enLista && ventasLeidasEn >= previa.desde);

  function nuevoIntento() {
    setClaveIntento(nuevaClave());
    setPrevia(null);
    setErrores({});
    setMarcados(new Set());
    registrar.reset();
  }

  /** Quita de lo elegido los lugares con esos `id`. */
  function soltar(ids: number[]) {
    setBorrador((actual) => {
      const elegidos = new Set(actual.elegidos);
      for (const id of ids) elegidos.delete(id);
      return { ...actual, elegidos };
    });
  }

  function enviar(e: FormEvent) {
    e.preventDefault();
    if (previa || guardando) return;
    setErrores({});
    setMarcados(new Set());
    setAviso(null);
    setSinConfirmar(false);
    anular.reset();
    const comun = {
      clave: claveIntento,
      tipo: borrador.tipo,
      nombre: borrador.nombre,
      telefono: borrador.telefono.trim() || null,
    };
    const pedido: RegistrarVenta = numerada
      ? { ...comun, lugares: elegidos.map((x) => x.id) }
      : { ...comun, cantidad: entero(borrador.cantidad) };
    registrar.mutate(pedido, {
      onSuccess: (venta) => {
        setClaveIntento(nuevaClave());
        if (venta.estado === "cancelado") {
          setAviso(
            "Esta venta ya se había anulado y no se registró de nuevo. Si hace falta, regístrala otra vez.",
          );
          return;
        }
        setBorrador(VACIO);
        setAviso(`Registramos la venta de ${venta.nombre}: ${formatearMonto(venta.total)}.`);
      },
      onError: (error) => {
        setErrores(error.campos);
        setPorEnfocar(ORDEN.find((campo) => error.campos[campo]) ?? null);
        if (error instanceof ErrorVenta) {
          setPrevia(error.previa && { venta: error.previa, desde: Date.now() });
          if (error.ocupados.length > 0) {
            setMarcados(new Set(error.ocupados));
            soltar(error.ocupados);
          }
        }
        // Lo que se ve quedó viejo: hay lugares tomados o quitados, o una venta que no se veía.
        if (error.status === 409 || error.campos.lugares) refrescar();
      },
    });
  }

  function confirmarAnulacion(venta: Venta) {
    setAviso(null);
    setSinConfirmar(false);
    // El error del último intento puede dejar de ser cierto; la clave no cambia.
    setErrores({});
    registrar.reset();
    anular.mutate(venta.id, {
      onSuccess: (anulada) => {
        if (anulada.id === previa?.venta.id) setPrevia({ ...previa, venta: anulada });
        setAviso(`Anulaste la venta de ${anulada.nombre}.`);
      },
      onError: (error) => {
        if (error.status === 404) refrescar();
      },
    });
  }

  const hayErrorDeCampo = ORDEN.some((campo) => errores[campo]);
  const propiedades = (campo: string) => ({
    id: campo,
    "aria-invalid": errores[campo] ? true : undefined,
    "aria-describedby": errores[campo] ? `${campo}-error` : undefined,
  });
  const mensaje = (campo: string) =>
    errores[campo] && (
      <p className={estilos.errorCampo} id={`${campo}-error`}>
        {errores[campo]}
      </p>
    );

  return (
    <section className={estilos.pagina}>
      <h1>Ventas manuales</h1>
      <p>{evento.nombre}</p>
      <Link className="enlace-tactil" to={`/admin/eventos/${evento.id}`}>
        Volver al evento
      </Link>
      {sinConfirmar && (
        <p className={estilos.error} role="alert">
          No pudimos confirmar tus últimos cambios. Revisa la lista de ventas antes de volver a
          vender.
        </p>
      )}
      {aviso && (
        <p className={estilos.aviso} role="status">
          {aviso}
        </p>
      )}

      <h2>Registrar venta</h2>
      {lugares.modalidad === null || lugares.modalidad === undefined ? (
        <>
          <p>Para vender, primero configura los lugares del evento.</p>
          <Link className="enlace-tactil" to={`/admin/eventos/${evento.id}/lugares`}>
            Configura los lugares
          </Link>
        </>
      ) : (
        <form onSubmit={enviar} noValidate>
          <fieldset className={estilos.formulario} disabled={guardando}>
            <p className={estilos.ayuda}>Precio base: {formatearMonto(evento.precio_base)}.</p>
            {numerada ? (
              // `tabIndex`: un error de lugares lleva el foco aquí.
              <div className={estilos.campo} {...propiedades("lugares")} tabIndex={-1}>
                <Cuadricula
                  filas={lugares.filas ?? 0}
                  columnas={lugares.columnas ?? 0}
                  celdas={vista}
                  elegidas={celdasElegidas}
                  onElegir={elegir}
                />
                <p>
                  {elegidos.length > 0
                    ? `Elegidos: ${elegidos.map((x) => x.etiqueta).join(", ")}`
                    : "Toca los lugares que vas a vender."}
                </p>
                {mensaje("lugares")}
              </div>
            ) : (
              <div className={estilos.campo}>
                <p>
                  Ocupados: {lugares.ocupados} de {lugares.cupo}
                </p>
                <label htmlFor="cantidad">Cantidad de lugares</label>
                <input
                  {...propiedades("cantidad")}
                  className={estilos.entrada}
                  value={borrador.cantidad}
                  onChange={(e) => cambiar({ cantidad: e.target.value })}
                  inputMode="numeric"
                  autoComplete="off"
                />
                {mensaje("cantidad")}
              </div>
            )}

            <fieldset className={estilos.tipos} {...propiedades("tipo")}>
              <legend>Tipo de venta</legend>
              {TIPOS.map(([valor, texto]) => (
                <label key={valor} className={estilos.opcion}>
                  <input
                    type="radio"
                    name="tipo"
                    checked={borrador.tipo === valor}
                    onChange={() => cambiar({ tipo: valor })}
                  />
                  {texto}
                </label>
              ))}
              {mensaje("tipo")}
            </fieldset>

            <div className={estilos.campo}>
              <label htmlFor="nombre">Nombre</label>
              <input
                {...propiedades("nombre")}
                className={estilos.entrada}
                value={borrador.nombre}
                onChange={(e) => cambiar({ nombre: e.target.value })}
                autoComplete="off"
              />
              {mensaje("nombre")}
            </div>
            <div className={estilos.campo}>
              <label htmlFor="telefono">Teléfono (opcional)</label>
              <input
                {...propiedades("telefono")}
                type="tel"
                className={estilos.entrada}
                value={borrador.telefono}
                onChange={(e) => cambiar({ telefono: e.target.value })}
                autoComplete="off"
              />
              {mensaje("telefono")}
            </div>

            {registrar.error && !hayErrorDeCampo && !previa && (
              <p className={estilos.error} role="alert">
                {registrar.error.message}
              </p>
            )}
            {previa && (
              <Registrada
                venta={previa.venta}
                enLista={enLista}
                anulada={anulada}
                onActualizar={refrescar}
                onConservar={() => {
                  nuevoIntento();
                  setBorrador(VACIO);
                }}
                onOtra={() => {
                  nuevoIntento();
                  // Los de una venta vigente ya no se pueden vender otra vez.
                  if (!anulada) soltar(previa.venta.lugares.map((x) => x.id));
                }}
              />
            )}
            {/* Sin esto, alguien podría registrar otra vez lo que sí se guardó. Junto al botón:
                más abajo, en el teléfono no se ve. */}
            {desactualizado && !sinRespuesta && !callarAviso && (
              <p className={estilos.error} role="alert">
                {SIN_ACTUALIZAR[desactualizado]}
              </p>
            )}
            {registrar.isPaused && <SinConexion />}
            <button className={estilos.principal} type="submit" disabled={previa !== null}>
              {registrar.isPaused
                ? ESPERANDO_CONEXION
                : registrar.isPending
                  ? "Guardando…"
                  : "Registrar venta"}
            </button>
          </fieldset>
        </form>
      )}

      <h2>Ventas registradas</h2>
      {anular.error && (
        <p className={estilos.error} role="alert">
          {anular.error.message}
        </p>
      )}
      {ventas.length === 0 ? (
        <p>Todavía no hay ventas.</p>
      ) : (
        <ul className={estilos.lista}>
          {ventas.map((venta) => (
            <Fila
              key={venta.id}
              venta={venta}
              registrada={venta.id === previa?.venta.id}
              bloqueado={guardando}
              enPausa={anular.isPaused && anular.variables === venta.id}
              onAnular={() => confirmarAnulacion(venta)}
            />
          ))}
        </ul>
      )}
    </section>
  );
}

type PropsRegistrada = {
  venta: Venta;
  enLista: boolean;
  anulada: boolean;
  onActualizar: () => void;
  onConservar: () => void;
  onOtra: () => void;
};

/** La clave ya es de una venta guardada con otros datos: la persona decide, nada se envía solo. */
function Registrada(props: PropsRegistrada) {
  const { venta, enLista, anulada, onActualizar, onConservar, onOtra } = props;
  const caja = useRef<HTMLDivElement>(null);
  // Al terminar de guardar, el formulario sigue bloqueado un instante: se enfoca el aviso.
  useEffect(() => caja.current?.focus(), []);
  const sinSaber = !anulada && !enLista;

  return (
    <div className={estilos.registrada} role="alert" tabIndex={-1} ref={caja}>
      <p>
        Esta venta ya se registró con otros datos.{" "}
        {anulada
          ? "Esa venta está anulada."
          : enLista
            ? "Está en la lista de abajo. Para corregirla, anúlala y registra otra aparte."
            : "Todavía no aparece en la lista de abajo. Actualízala antes de decidir."}
      </p>
      <p>
        Guardada: {venta.nombre}, {detalleDe(venta)}, {formatearMonto(venta.total)}.
      </p>
      <div className={estilos.acciones}>
        <button type="button" className={estilos.boton} onClick={onConservar}>
          {anulada ? "Empezar otra venta" : "Conservar la registrada"}
        </button>
        {sinSaber ? (
          <button type="button" className={estilos.boton} onClick={onActualizar}>
            Actualizar la lista
          </button>
        ) : (
          <button type="button" className={estilos.boton} onClick={onOtra}>
            Registrar otra venta aparte
          </button>
        )}
      </div>
    </div>
  );
}

type PropsFila = {
  venta: Venta;
  registrada: boolean;
  bloqueado: boolean;
  /** Su anulación espera a que vuelva la conexión. */
  enPausa: boolean;
  onAnular: () => void;
};

function Fila({ venta, registrada, bloqueado, enPausa, onAnular }: PropsFila) {
  const [confirmando, setConfirmando] = useState(false);
  const boton = useRef<HTMLButtonElement>(null);
  const [devolverFoco, setDevolverFoco] = useState(false);
  const referencia = formatearReferencia(venta.referencia);

  useEffect(() => {
    if (devolverFoco) {
      boton.current?.focus();
      setDevolverFoco(false);
    }
  }, [devolverFoco]);

  return (
    <li className={registrada ? `${estilos.fila} ${estilos.resaltada}` : estilos.fila}>
      {registrada && <p className={estilos.marca}>Ya registrada</p>}
      <p className={estilos.nombre}>{venta.nombre}</p>
      <p>
        {venta.tipo === "cortesia" ? "Cortesía" : "Efectivo"} · {detalleDe(venta)} ·{" "}
        {formatearMonto(venta.total)}
      </p>
      <p className={estilos.ayuda}>
        {referencia} · {formatearFecha(venta.creado_en)}
        {venta.telefono && ` · ${venta.telefono}`}
      </p>
      {enPausa && <SinConexion />}
      {confirmando ? (
        <Confirmacion
          pregunta={`¿Anular la venta de ${venta.nombre}? Sus lugares quedarán libres.`}
          bloqueado={bloqueado}
          si="Sí, anular"
          no="No, conservar"
          onSi={() => {
            setConfirmando(false);
            onAnular();
          }}
          onNo={() => {
            setConfirmando(false);
            setDevolverFoco(true);
          }}
        />
      ) : (
        <button
          type="button"
          className={estilos.boton}
          aria-label={`Anular la venta de ${venta.nombre}, ${referencia}`}
          disabled={bloqueado}
          ref={boton}
          onClick={() => setConfirmando(true)}
        >
          Anular
        </button>
      )}
    </li>
  );
}
