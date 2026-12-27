import { type FormEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router";
import { type Evento, useEvento } from "../../api/eventos";
import {
  claveGuardarGastos,
  type EditarGasto,
  ErrorGasto,
  type Gasto,
  type Gastos as Lista,
  useAgregarGasto,
  useAnularGasto,
  useEditarGasto,
  useGastos,
  useRefrescarGastos,
} from "../../api/gastos";
import { useAviso, useGuardadoPrevio } from "../../api/guardado";
import { type Motivo, useSinActualizar } from "../../api/lectura";
import { Confirmacion } from "../../componentes/Confirmacion";
import { ESPERANDO_CONEXION, GuardadoEnCurso, SinConexion } from "../../componentes/SinConexion";
import { formatearMonto } from "../../lib/formato";
import { nuevaClave } from "../../lib/intento";
import estilos from "./Gastos.module.css";
import { NoEncontrada } from "./MarcoAdmin";

export function Gastos() {
  const id = Number(useParams().id);
  if (!Number.isInteger(id)) {
    return <NoEncontrada />;
  }
  // Con `key`, nada de un evento pasa a otro.
  return <Carga key={id} id={id} />;
}

function Carga({ id }: { id: number }) {
  const evento = useEvento(id);
  const gastos = useGastos(id);
  const previo = useGuardadoPrevio(claveGuardarGastos(id));
  const desactualizada = useSinActualizar(gastos);

  // La lista y el total saldrían sin lo que se está guardando.
  if (previo.estado === "pending") {
    return (
      <GuardadoEnCurso enPausa={previo.enPausa}>
        Guardando tus cambios en los gastos…
      </GuardadoEnCurso>
    );
  }
  if (evento.isPending || gastos.isPending) {
    return <p role="status">Cargando…</p>;
  }
  if (evento.data === null || gastos.data === null) {
    return <NoEncontrada />;
  }
  if (evento.data === undefined || gastos.data === undefined) {
    return <p role="alert">{(evento.error ?? gastos.error)?.message}</p>;
  }
  return (
    <Contenido
      evento={evento.data}
      lista={gastos.data}
      leidaEn={gastos.dataUpdatedAt}
      desactualizada={desactualizada}
      avisar={previo.avisar}
    />
  );
}

type Campos = { concepto: string; monto: string };

const VACIO: Campos = { concepto: "", monto: "" };

/** Los campos, en el orden en que se ven. */
const ORDEN = ["concepto", "monto"] as const;

const SIN_ACTUALIZAR: Record<Motivo, string> = {
  error: "No pudimos actualizar la lista. Recarga la página antes de agregar otro.",
  // Sin red no se pide recargar: se perdería lo escrito.
  "sin-conexion": "No hay conexión. Espera a que vuelva antes de agregar otro gasto.",
};

const MENSAJE_NO_ESTA = "No encontramos este gasto. Revisa la lista.";

type PropsContenido = {
  evento: Evento;
  lista: Lista;
  /** Cuándo se leyó la lista, en milisegundos. */
  leidaEn: number;
  /** Por qué no se pudo leer de nuevo: se ve la anterior. */
  desactualizada?: Motivo;
  avisar?: () => void;
};

function Contenido(props: PropsContenido) {
  const { evento, lista, leidaEn, desactualizada, avisar } = props;
  const agregar = useAgregarGasto(evento.id);
  const editar = useEditarGasto(evento.id);
  const anular = useAnularGasto(evento.id);
  const refrescar = useRefrescarGastos(evento.id);
  const [borrador, setBorrador] = useState(VACIO);
  // Una por intento (RN-7): reintentar con la misma no suma dos veces. Solo cambia cuando el
  // servidor responde el gasto o cuando la persona decide agregar otro.
  const [claveIntento, setClaveIntento] = useState(nuevaClave);
  const [errores, setErrores] = useState<Record<string, string>>({});
  /** El gasto que el servidor ya tiene con esta clave y otros datos. */
  const [registrado, setRegistrado] = useState<{ gasto: Gasto; desde: number } | null>(null);
  /** El gasto en edición, como estaba al abrirlo. */
  const [editando, setEditando] = useState<Gasto | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  /** Por qué un gasto dejó de estar en la lista. */
  const [yaNoEsta, setYaNoEsta] = useState<string | null>(null);
  const [porEnfocar, setPorEnfocar] = useState<string | null>(null);
  const [sinConfirmar, setSinConfirmar] = useState(useAviso(avisar));
  const guardando = agregar.isPending || editar.isPending || anular.isPending;
  const enPausa = agregar.isPaused || editar.isPaused || anular.isPaused;
  // En pausa ya se avisa que saldrá solo, y al volver la red la lista se relee después del envío:
  // decir entonces que no hay conexión lo contradiría.
  const callarAviso = enPausa || (guardando && desactualizada === "sin-conexion");

  // Después de pintar: mientras se guarda, el campo está bloqueado y no toma el foco.
  useEffect(() => {
    if (porEnfocar && !guardando) {
      document.getElementById(porEnfocar)?.focus();
      setPorEnfocar(null);
    }
  }, [porEnfocar, guardando]);

  const estaEnLista = (gasto: Gasto) => lista.gastos.some((x) => x.id === gasto.id);
  // Una recarga no cierra la fila en edición: lo escrito sigue ahí hasta guardar o cancelar.
  const filas =
    editando && !estaEnLista(editando)
      ? [...lista.gastos, editando].sort((a, b) => b.id - a.id)
      : lista.gastos;

  /** Lo que dijo la acción anterior puede dejar de ser cierto. La clave no cambia. */
  function limpiarMensajes() {
    setAviso(null);
    setYaNoEsta(null);
    setSinConfirmar(false);
    setErrores({});
    agregar.reset();
    editar.reset();
    anular.reset();
  }

  /** Si es el del aviso del 409, el aviso muestra cómo quedó. */
  function actualizarRegistrado(gasto: Gasto) {
    setRegistrado((actual) => (actual?.gasto.id === gasto.id ? { ...actual, gasto } : actual));
  }

  /** La fila desaparece: el mensaje queda arriba de la lista. */
  function quitar(mensaje: string) {
    setYaNoEsta(mensaje);
    setPorEnfocar("lista-titulo");
    refrescar();
  }

  function nuevoIntento() {
    setClaveIntento(nuevaClave());
    setRegistrado(null);
    setErrores({});
    agregar.reset();
    setPorEnfocar("concepto");
  }

  function escribir(cambios: Partial<Campos>) {
    setBorrador((actual) => ({ ...actual, ...cambios }));
    setAviso(null);
  }

  function enviar(e: FormEvent) {
    e.preventDefault();
    if (registrado || guardando) return;
    limpiarMensajes();
    const pedido = { concepto: borrador.concepto, monto: borrador.monto.trim() };
    agregar.mutate(
      { clave: claveIntento, ...pedido },
      {
        onSuccess: (gasto) => {
          setClaveIntento(nuevaClave());
          if (gasto.anulado) {
            setAviso(
              "Este gasto ya se había anulado y no se agregó de nuevo. Si hace falta, agrégalo otra vez.",
            );
            setPorEnfocar("concepto");
            return;
          }
          setBorrador(VACIO);
          setAviso(`Agregamos ${gasto.concepto}: ${formatearMonto(gasto.monto)}.`);
          setPorEnfocar("concepto");
        },
        onError: (error) => {
          setErrores(error.campos);
          setPorEnfocar(ORDEN.find((campo) => error.campos[campo]) ?? null);
          if (error instanceof ErrorGasto && error.guardado) {
            setRegistrado({ gasto: error.guardado, desde: Date.now() });
            refrescar();
          }
        },
      },
    );
  }

  function guardarEdicion(gasto: Gasto, cambios: EditarGasto) {
    limpiarMensajes();
    editar.mutate(
      { gasto: gasto.id, cambios },
      {
        onSuccess: (guardado) => {
          setEditando(null);
          actualizarRegistrado(guardado);
          setAviso(`Guardamos ${guardado.concepto}: ${formatearMonto(guardado.monto)}.`);
          setPorEnfocar(`editar-${guardado.id}`);
        },
        onError: (error) => {
          if (error.status === 409 || error.status === 404) {
            setEditando(null);
            if (error instanceof ErrorGasto && error.guardado) actualizarRegistrado(error.guardado);
            quitar(error.status === 404 ? MENSAJE_NO_ESTA : error.message);
            return;
          }
          const campo = ORDEN.find((uno) => error.campos[uno]);
          if (campo) setPorEnfocar(`editar-${campo}`);
        },
      },
    );
  }

  function anularGasto(gasto: Gasto) {
    limpiarMensajes();
    anular.mutate(gasto.id, {
      onSuccess: (anulado) => {
        actualizarRegistrado(anulado);
        setAviso(`Anulaste el gasto ${anulado.concepto}.`);
        setPorEnfocar("lista-titulo");
      },
      onError: (error) => {
        if (error.status === 404) quitar(MENSAJE_NO_ESTA);
        // El error sale bajo el título, que puede estar lejos de la fila.
        else setPorEnfocar("lista-titulo");
      },
    });
  }

  function cancelarEdicion(gasto: Gasto) {
    editar.reset();
    setEditando(null);
    setPorEnfocar(estaEnLista(gasto) ? `editar-${gasto.id}` : "lista-titulo");
  }

  const hayErrorDeCampo = ORDEN.some((campo) => errores[campo]);
  const errorDeLista = yaNoEsta ?? (anular.error?.status === 404 ? null : anular.error?.message);

  return (
    <section className={estilos.pagina}>
      <h1>Gastos</h1>
      <p>{evento.nombre}</p>
      <Link className="enlace-tactil" to={`/admin/eventos/${evento.id}`}>
        Volver al evento
      </Link>
      {sinConfirmar && (
        <p className={estilos.error} role="alert">
          No pudimos confirmar tus últimos cambios. Revisa la lista de gastos antes de agregar otro.
        </p>
      )}
      {aviso && (
        <p className={estilos.aviso} role="status">
          {aviso}
        </p>
      )}
      {/* Sin esto, alguien podría capturar otra vez lo que sí se guardó. */}
      {desactualizada && !callarAviso && (
        <p className={estilos.error} role="alert">
          {SIN_ACTUALIZAR[desactualizada]}
        </p>
      )}

      <h2>Agregar gasto</h2>
      <form onSubmit={enviar} noValidate aria-label="Agregar gasto">
        <fieldset className={estilos.formulario} disabled={guardando}>
          <CamposDeGasto prefijo="" valores={borrador} errores={errores} onCambio={escribir} />
          {agregar.error && !hayErrorDeCampo && !registrado && (
            <p className={estilos.error} role="alert">
              {errores.clave ?? agregar.error.message}
            </p>
          )}
          {registrado && (
            <Registrado
              // Como está en la lista, si sigue ahí; una lectura anterior al 409 puede ser vieja.
              gasto={
                (leidaEn >= registrado.desde &&
                  lista.gastos.find((x) => x.id === registrado.gasto.id)) ||
                registrado.gasto
              }
              enLista={estaEnLista(registrado.gasto)}
              // Fuera de una lista leída después del 409, ya no está vigente.
              anulado={
                registrado.gasto.anulado ||
                (!estaEnLista(registrado.gasto) && leidaEn >= registrado.desde)
              }
              onConservar={() => {
                nuevoIntento();
                setBorrador(VACIO);
              }}
              onOtro={nuevoIntento}
            />
          )}
          {agregar.isPaused && <SinConexion />}
          <button className={estilos.principal} type="submit" disabled={registrado !== null}>
            {agregar.isPaused
              ? ESPERANDO_CONEXION
              : agregar.isPending
                ? "Guardando…"
                : "Agregar gasto"}
          </button>
        </fieldset>
      </form>

      <h2 id="lista-titulo" tabIndex={-1}>
        Gastos registrados
      </h2>
      {errorDeLista && (
        <p className={estilos.error} role="alert">
          {errorDeLista}
        </p>
      )}
      <p className={estilos.total}>Total de gastos: {formatearMonto(lista.total)}</p>
      {filas.length === 0 ? (
        <p>Todavía no hay gastos.</p>
      ) : (
        <ul className={estilos.lista}>
          {filas.map((gasto) => (
            <li key={gasto.id} className={estilos.fila}>
              {editando?.id === gasto.id ? (
                <Edicion
                  gasto={editando}
                  errores={editar.error?.campos ?? {}}
                  error={editar.error?.message}
                  guardando={editar.isPending}
                  enPausa={editar.isPaused}
                  bloqueado={guardando}
                  onGuardar={(cambios) => guardarEdicion(gasto, cambios)}
                  onCancelar={() => cancelarEdicion(gasto)}
                />
              ) : (
                <Fila
                  gasto={gasto}
                  bloqueado={guardando}
                  otroEnEdicion={editando !== null}
                  enPausa={anular.isPaused && anular.variables === gasto.id}
                  onEditar={() => {
                    limpiarMensajes();
                    setEditando(gasto);
                  }}
                  onAnular={() => anularGasto(gasto)}
                />
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

type PropsCampos = {
  /** Distingue los `id` del alta de los de la fila en edición. */
  prefijo: string;
  valores: Campos;
  errores: Record<string, string>;
  onCambio: (cambios: Partial<Campos>) => void;
};

const ETIQUETAS: Record<keyof Campos, string> = { concepto: "Concepto", monto: "Monto" };

function CamposDeGasto({ prefijo, valores, errores, onCambio }: PropsCampos) {
  return ORDEN.map((campo): ReactNode => {
    const id = `${prefijo}${campo}`;
    return (
      <div key={campo} className={estilos.campo}>
        <label htmlFor={id}>{ETIQUETAS[campo]}</label>
        <input
          id={id}
          className={estilos.entrada}
          value={valores[campo]}
          onChange={(e) => onCambio({ [campo]: e.target.value })}
          inputMode={campo === "monto" ? "decimal" : undefined}
          autoComplete="off"
          aria-invalid={errores[campo] ? true : undefined}
          aria-describedby={errores[campo] ? `${id}-error` : undefined}
        />
        {errores[campo] && (
          <p className={estilos.errorCampo} id={`${id}-error`}>
            {errores[campo]}
          </p>
        )}
      </div>
    );
  });
}

type PropsRegistrado = {
  gasto: Gasto;
  enLista: boolean;
  anulado: boolean;
  onConservar: () => void;
  onOtro: () => void;
};

/** La clave ya es de un gasto guardado con otros datos: la persona decide, nada se envía solo. */
function Registrado({ gasto, enLista, anulado, onConservar, onOtro }: PropsRegistrado) {
  const caja = useRef<HTMLDivElement>(null);
  // Al terminar de guardar, el formulario sigue bloqueado un instante: se enfoca el aviso.
  useEffect(() => caja.current?.focus(), []);

  return (
    <div className={estilos.registrado} role="alert" tabIndex={-1} ref={caja}>
      <p>
        Este gasto ya se registró con otros datos.{" "}
        {anulado
          ? "Ese gasto está anulado."
          : enLista && "Si solo querías corregirlo, edítalo en la lista de abajo."}
      </p>
      <p>
        Guardado: {gasto.concepto}, {formatearMonto(gasto.monto)}.
      </p>
      <div className={estilos.acciones}>
        <button type="button" className={estilos.boton} onClick={onConservar}>
          {anulado ? "Empezar otro gasto" : "Conservar el registrado"}
        </button>
        <button type="button" className={estilos.boton} onClick={onOtro}>
          Agregar otro aparte
        </button>
      </div>
    </div>
  );
}

type PropsEdicion = {
  gasto: Gasto;
  errores: Record<string, string>;
  /** El error del último guardado, si no es de un campo. */
  error?: string;
  guardando: boolean;
  /** Sin conexión, el guardado todavía no sale. */
  enPausa: boolean;
  bloqueado: boolean;
  onGuardar: (cambios: EditarGasto) => void;
  onCancelar: () => void;
};

function Edicion(props: PropsEdicion) {
  const { gasto, errores, error, guardando, enPausa, bloqueado, onGuardar, onCancelar } = props;
  const [valores, setValores] = useState({ concepto: gasto.concepto, monto: gasto.monto });
  /** Los campos que ya se mandaron: sin respuesta, pudieron guardarse. */
  const enviados = useRef(new Set<keyof Campos>());
  useEffect(() => document.getElementById("editar-concepto")?.focus(), []);

  return (
    <form
      aria-label={`Editar el gasto ${gasto.concepto}`}
      noValidate
      onSubmit={(e) => {
        e.preventDefault();
        if (bloqueado) return;
        // Solo lo cambiado: lo demás pudo corregirse desde otro dispositivo y no se revierte.
        const cambios: EditarGasto = {};
        for (const campo of ORDEN) {
          const valor = valores[campo].trim();
          if (valor !== gasto[campo] || enviados.current.has(campo)) {
            cambios[campo] = valor;
            enviados.current.add(campo);
          }
        }
        onGuardar(cambios);
      }}
    >
      <fieldset className={estilos.formulario} disabled={bloqueado}>
        <CamposDeGasto
          prefijo="editar-"
          valores={valores}
          errores={errores}
          onCambio={(cambios) => setValores((actual) => ({ ...actual, ...cambios }))}
        />
        {error && !ORDEN.some((campo) => errores[campo]) && (
          <p className={estilos.error} role="alert">
            {error}
          </p>
        )}
        {enPausa && <SinConexion />}
        <div className={estilos.acciones}>
          <button type="submit" className={estilos.boton}>
            {enPausa ? ESPERANDO_CONEXION : guardando ? "Guardando…" : "Guardar"}
          </button>
          <button type="button" className={estilos.boton} onClick={onCancelar}>
            Cancelar
          </button>
        </div>
      </fieldset>
    </form>
  );
}

type PropsFila = {
  gasto: Gasto;
  bloqueado: boolean;
  otroEnEdicion: boolean;
  /** Su anulación espera a que vuelva la conexión. */
  enPausa: boolean;
  onEditar: () => void;
  onAnular: () => void;
};

function Fila(props: PropsFila) {
  const { gasto, bloqueado, otroEnEdicion, enPausa, onEditar, onAnular } = props;
  const [confirmando, setConfirmando] = useState(false);
  const boton = useRef<HTMLButtonElement>(null);
  const [devolverFoco, setDevolverFoco] = useState(false);
  const monto = formatearMonto(gasto.monto);
  // Con el monto, dos gastos del mismo concepto no suenan igual.
  const cual = `${gasto.concepto}, ${monto}`;

  useEffect(() => {
    if (devolverFoco) {
      boton.current?.focus();
      setDevolverFoco(false);
    }
  }, [devolverFoco]);

  return (
    <>
      <p className={estilos.concepto}>{gasto.concepto}</p>
      <p>{monto}</p>
      {enPausa && <SinConexion />}
      {confirmando ? (
        <Confirmacion
          pregunta={`¿Anular el gasto ${gasto.concepto} de ${monto}? Dejará de sumar en el total.`}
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
        <div className={estilos.acciones}>
          <button
            type="button"
            id={`editar-${gasto.id}`}
            className={estilos.boton}
            aria-label={`Editar el gasto ${cual}`}
            disabled={bloqueado || otroEnEdicion}
            onClick={onEditar}
          >
            Editar
          </button>
          <button
            type="button"
            className={estilos.boton}
            aria-label={`Anular el gasto ${cual}`}
            disabled={bloqueado}
            ref={boton}
            onClick={() => setConfirmando(true)}
          >
            Anular
          </button>
        </div>
      )}
    </>
  );
}
