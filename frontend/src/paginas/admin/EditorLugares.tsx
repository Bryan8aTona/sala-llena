import { type FormEvent, useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router";
import { useAviso, useGuardadoPrevio } from "../../api/guardado";
import {
  type ConfigurarLugares,
  claveLugares,
  ErrorLugares,
  type Lugares,
  useGuardarLugares,
  useLugares,
} from "../../api/lugares";
import { type CeldaVista, Cuadricula } from "../../componentes/Cuadricula";
import { ESPERANDO_CONEXION, GuardadoEnCurso, SinConexion } from "../../componentes/SinConexion";
import {
  aPedidos,
  type Celda,
  type Celdas,
  clave,
  completar,
  conPasillo,
  desdeLugares,
} from "../../lib/cuadricula";
import { entero, formatearMonto } from "../../lib/formato";
import estilos from "./EditorLugares.module.css";
import { NoEncontrada } from "./MarcoAdmin";

export function EditorLugares() {
  const id = Number(useParams().id);
  if (!Number.isInteger(id)) {
    return <NoEncontrada />;
  }
  // Con `key`, nada de un evento pasa a otro.
  return <Carga key={id} id={id} />;
}

function Carga({ id }: { id: number }) {
  const lugares = useLugares(id);
  const previo = useGuardadoPrevio(claveLugares(id));

  // Un editor ahora saldría con lo anterior, y guardarlo revertiría el cambio.
  if (previo.estado === "pending") {
    return <GuardadoEnCurso enPausa={previo.enPausa}>Guardando los lugares…</GuardadoEnCurso>;
  }
  if (lugares.isPending) {
    return <p role="status">Cargando…</p>;
  }
  if (lugares.data === undefined) {
    return <p role="alert">{lugares.error?.message}</p>;
  }
  if (lugares.data === null) {
    return <NoEncontrada />;
  }
  return <Editor id={id} inicial={lugares.data} avisar={previo.avisar} />;
}

type Modalidad = ConfigurarLugares["modalidad"];
type Posicion = { fila: number; columna: number };

/** Lo que hay en pantalla. Se rehace con la respuesta al guardar, para tener los `id` nuevos. */
function borradorDe(lugares: Lugares) {
  const filas = lugares.filas ?? 0;
  const columnas = lugares.columnas ?? 0;
  return {
    modalidad: lugares.modalidad ?? null,
    filas,
    columnas,
    celdas: desdeLugares(lugares.lugares, filas, columnas),
    textoFilas: String(lugares.filas ?? ""),
    textoColumnas: String(lugares.columnas ?? ""),
    cupo: String(lugares.cupo ?? ""),
  };
}

// Solo para poder dibujar; el servidor valida lo mismo al guardar (RN-9).
function dimension(texto: string): number | null {
  const numero = Number(texto);
  return Number.isInteger(numero) && numero >= 1 && numero <= 50 ? numero : null;
}

function precioVisible(precio: string): string | undefined {
  if (!precio.trim()) return undefined;
  try {
    return formatearMonto(precio);
  } catch {
    return precio;
  }
}

const cuantos = (n: number) => `${n.toLocaleString("es-MX")} ${n === 1 ? "lugar" : "lugares"}`;

/** Cuántos lugares guardados desaparecen con lo que hay en pantalla. */
function quitados(guardado: Lugares, modalidad: Modalidad | null, celdas: Celdas, p: Posicion) {
  if (modalidad === null || !guardado.modalidad) return 0;
  if (guardado.modalidad === "general") {
    return modalidad === "general" ? 0 : (guardado.cupo ?? 0);
  }
  if (modalidad === "general") return guardado.lugares.length;
  const quedan = new Set(aPedidos(celdas, p.fila, p.columna).lugares.map((x) => x.id));
  return guardado.lugares.filter((lugar) => !quedan.has(lugar.id)).length;
}

type Errores = { generales: Record<string, string>; celdas: Map<string, Record<string, string>> };
const SIN_ERRORES: Errores = { generales: {}, celdas: new Map() };

type PropsEditor = { id: number; inicial: Lugares; avisar?: () => void };

function Editor({ id, inicial, avisar }: PropsEditor) {
  const guardar = useGuardarLugares(id);
  const [guardado, setGuardado] = useState(inicial);
  const [borrador, setBorrador] = useState(() => borradorDe(inicial));
  const [elegida, setElegida] = useState<Posicion | null>(null);
  const [errores, setErrores] = useState<Errores>(SIN_ERRORES);
  const [erroresTamano, setErroresTamano] = useState<Record<string, string>>({});
  const [exito, setExito] = useState(false);
  const [porEnfocar, setPorEnfocar] = useState<string | null>(null);
  const [sinConfirmar, setSinConfirmar] = useState(useAviso(avisar));

  const { modalidad, filas, columnas, celdas } = borrador;
  const elegir = useCallback((fila: number, columna: number) => setElegida({ fila, columna }), []);

  useEffect(() => {
    if (porEnfocar) {
      document.getElementById(porEnfocar)?.focus();
      setPorEnfocar(null);
    }
  }, [porEnfocar]);

  function cambiar(cambios: Partial<typeof borrador>) {
    setBorrador((actual) => ({ ...actual, ...cambios }));
    setExito(false);
  }

  function cambiarModalidad(nueva: Modalidad) {
    cambiar({ modalidad: nueva });
    setErrores(SIN_ERRORES);
    guardar.reset();
  }

  function aplicarTamano(evento: FormEvent) {
    evento.preventDefault();
    const nuevasFilas = dimension(borrador.textoFilas);
    const nuevasColumnas = dimension(borrador.textoColumnas);
    setErroresTamano({
      ...(nuevasFilas ? {} : { filas: "Escribe un número entero de filas, de 1 a 50." }),
      ...(nuevasColumnas ? {} : { columnas: "Escribe un número entero de columnas, de 1 a 50." }),
    });
    if (!nuevasFilas || !nuevasColumnas) return;
    cambiar({
      filas: nuevasFilas,
      columnas: nuevasColumnas,
      celdas: completar(celdas, nuevasFilas, nuevasColumnas),
      textoFilas: String(nuevasFilas),
      textoColumnas: String(nuevasColumnas),
    });
    setElegida(null);
    // Los errores del servidor apuntaban a la cuadrícula anterior.
    setErrores(SIN_ERRORES);
    guardar.reset();
  }

  function alFallar(error: Error, claves: string[]) {
    if (!(error instanceof ErrorLugares)) return;
    const marcadas = new Map<string, Record<string, string>>();
    error.porLugar.forEach((fallas, i) => {
      if (claves[i] && Object.keys(fallas).length > 0) marcadas.set(claves[i], fallas);
    });
    setErrores({ generales: error.campos, celdas: marcadas });
    const primera = marcadas.entries().next().value;
    if (primera) {
      const [fila = 0, columna = 0] = primera[0].split(",").map(Number);
      setElegida({ fila, columna });
      setPorEnfocar("etiqueta" in primera[1] ? "lugar-etiqueta" : "lugar-precio");
    } else {
      const campo = ["filas", "columnas", "cupo"].find((nombre) => error.campos[nombre]);
      if (campo) setPorEnfocar(campo);
    }
  }

  function enviar() {
    if (modalidad === null) return;
    const pedidos = aPedidos(celdas, filas, columnas);
    const cuerpo: ConfigurarLugares =
      modalidad === "general"
        ? { modalidad, cupo: entero(borrador.cupo) }
        : { modalidad, filas, columnas, lugares: pedidos.lugares };
    setErrores(SIN_ERRORES);
    setExito(false);
    setSinConfirmar(false);
    guardar.mutate(cuerpo, {
      onSuccess: (nuevo) => {
        setGuardado(nuevo);
        setBorrador(borradorDe(nuevo));
        setExito(true);
      },
      onError: (error) => alFallar(error, pedidos.claves),
    });
  }

  const sinAplicar =
    modalidad === "numerada" &&
    (borrador.textoFilas !== String(filas || "") ||
      borrador.textoColumnas !== String(columnas || ""));
  const sinCuadricula = modalidad === "numerada" && filas === 0;
  const n = quitados(guardado, modalidad, celdas, { fila: filas, columna: columnas });
  const cambiaModalidad = Boolean(guardado.modalidad) && modalidad !== guardado.modalidad;
  const hayErrorVisible = Object.keys(errores.generales).length > 0;

  const vista = new Map<string, CeldaVista>();
  for (const [llave, celda] of celdas) {
    if (!celda.pasillo) {
      vista.set(llave, {
        etiqueta: celda.etiqueta,
        ocupado: celda.ocupado,
        detalle: precioVisible(celda.precio),
        error: errores.celdas.has(llave),
      });
    }
  }
  const llaveElegida = elegida ? clave(elegida.fila, elegida.columna) : null;

  return (
    <section className={estilos.pagina}>
      <h1>Lugares</h1>
      <Link className="enlace-tactil" to={`/admin/eventos/${id}`}>
        Volver al evento
      </Link>
      {sinConfirmar && (
        <p className={estilos.error} role="alert">
          No pudimos confirmar tus últimos cambios. Revisa los datos antes de guardar.
        </p>
      )}

      {/* Al guardar se rehace con la respuesta: lo editado mientras tanto se perdería. */}
      <fieldset className={estilos.editor} disabled={guardar.isPending}>
        <fieldset className={estilos.modalidad} disabled={!guardado.modalidad_editable}>
          <legend>Modalidad</legend>
          {(
            [
              ["numerada", "Lugares numerados"],
              ["general", "Entrada general"],
            ] as const
          ).map(([valor, texto]) => (
            <label key={valor} className={estilos.opcion}>
              <input
                type="radio"
                name="modalidad"
                checked={modalidad === valor}
                onChange={() => cambiarModalidad(valor)}
              />
              {texto}
            </label>
          ))}
        </fieldset>
        {!guardado.modalidad_editable && (
          <p className={estilos.ayuda}>
            El evento ya tiene apartados o ventas: la modalidad no se puede cambiar.
          </p>
        )}
        <Mensaje texto={errores.generales.modalidad} />
        {cambiaModalidad && n > 0 && (
          <p className={estilos.advertencia} role="status">
            {guardado.modalidad === "general"
              ? `Al guardar se quitará el cupo de ${cuantos(n)}.`
              : n === 1
                ? "Al guardar se quitará el lugar de la cuadrícula, con su etiqueta y precio."
                : `Al guardar se quitarán los ${cuantos(n)} de la cuadrícula, con sus etiquetas y precios.`}
          </p>
        )}

        {modalidad === "numerada" && (
          <>
            <form className={estilos.tamano} onSubmit={aplicarTamano} noValidate>
              <Entrada
                id="filas"
                etiqueta="Filas"
                valor={borrador.textoFilas}
                error={erroresTamano.filas ?? errores.generales.filas}
                onCambio={(textoFilas) => cambiar({ textoFilas })}
                inputMode="numeric"
              />
              <Entrada
                id="columnas"
                etiqueta="Columnas"
                valor={borrador.textoColumnas}
                error={erroresTamano.columnas ?? errores.generales.columnas}
                onCambio={(textoColumnas) => cambiar({ textoColumnas })}
                inputMode="numeric"
              />
              <button className={estilos.boton} type="submit">
                Aplicar tamaño
              </button>
            </form>
            {filas > 0 && (
              <>
                <p className={estilos.ayuda}>
                  Toca una celda para cambiar su etiqueta o su precio, o para volverla pasillo.
                </p>
                <Cuadricula
                  filas={filas}
                  columnas={columnas}
                  celdas={vista}
                  elegidas={new Set(llaveElegida ? [llaveElegida] : [])}
                  edicion
                  onElegir={elegir}
                />
              </>
            )}
            {elegida && llaveElegida && (
              <Panel
                posicion={elegida}
                celda={celdas.get(llaveElegida)}
                errores={errores.celdas.get(llaveElegida) ?? {}}
                onCambio={(celda) => cambiar({ celdas: new Map(celdas).set(llaveElegida, celda) })}
                onPasillo={(pasillo) =>
                  cambiar({ celdas: conPasillo(celdas, elegida.fila, elegida.columna, pasillo) })
                }
              />
            )}
            <Mensaje texto={errores.generales.lugares} />
            <Mensaje texto={errores.generales.lugares_quitados} />
          </>
        )}

        {modalidad === "general" && (
          <div className={estilos.tarjeta}>
            <Entrada
              id="cupo"
              etiqueta="Cupo (lugares)"
              valor={borrador.cupo}
              error={errores.generales.cupo}
              onCambio={(cupo) => cambiar({ cupo })}
              inputMode="numeric"
            />
            {guardado.modalidad === "general" && guardado.ocupados > 0 && (
              <p className={estilos.ayuda}>Lugares ocupados: {guardado.ocupados}.</p>
            )}
          </div>
        )}

        {modalidad !== null && (
          <>
            {!cambiaModalidad && n > 0 && (
              <p className={estilos.advertencia} role="status">
                {`Al guardar se ${n === 1 ? "quitará" : "quitarán"} ${cuantos(n)}.`}
              </p>
            )}
            {sinAplicar && <p className={estilos.ayuda}>Toca «Aplicar tamaño» antes de guardar.</p>}
            {guardar.error && (!hayErrorVisible || errores.celdas.size > 0) && (
              <p className={estilos.error} role="alert">
                {guardar.error.message}
              </p>
            )}
            {exito && (
              <p className={estilos.aviso} role="status">
                Guardamos los lugares.
              </p>
            )}
            {guardar.isPaused && <SinConexion />}
            <button
              className={estilos.principal}
              type="button"
              onClick={enviar}
              disabled={guardar.isPending || sinAplicar || sinCuadricula}
            >
              {guardar.isPaused
                ? ESPERANDO_CONEXION
                : guardar.isPending
                  ? "Guardando…"
                  : n > 0
                    ? `Guardar y quitar ${cuantos(n)}`
                    : "Guardar"}
            </button>
          </>
        )}
      </fieldset>
    </section>
  );
}

function Mensaje({ texto }: { texto?: string }) {
  return texto ? (
    <p className={estilos.error} role="alert">
      {texto}
    </p>
  ) : null;
}

type PropsEntrada = {
  id: string;
  etiqueta: string;
  valor: string;
  error?: string;
  onCambio: (valor: string) => void;
  inputMode?: "numeric" | "decimal";
  disabled?: boolean;
};

function Entrada({ id, etiqueta, error, valor, onCambio, ...resto }: PropsEntrada) {
  return (
    <div className={estilos.campo}>
      <label htmlFor={id}>{etiqueta}</label>
      <input
        {...resto}
        id={id}
        className={estilos.entrada}
        value={valor}
        onChange={(e) => onCambio(e.target.value)}
        autoComplete="off"
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-error` : undefined}
      />
      {error && (
        <p className={estilos.errorCampo} id={`${id}-error`}>
          {error}
        </p>
      )}
    </div>
  );
}

type PropsPanel = {
  posicion: Posicion;
  celda?: Celda;
  errores: Record<string, string>;
  onCambio: (celda: Celda) => void;
  onPasillo: (pasillo: boolean) => void;
};

/** Los datos de la celda elegida. De un lugar ocupado solo cambia el precio (RN-11). */
function Panel({ posicion, celda, errores, onCambio, onPasillo }: PropsPanel) {
  if (!celda) return null;
  const titulo = `Fila ${posicion.fila + 1}, columna ${posicion.columna + 1}`;
  return (
    <section className={estilos.tarjeta} aria-label={titulo}>
      <h2>{titulo}</h2>
      {celda.ocupado && (
        <p className={estilos.ayuda}>
          Este lugar está ocupado: puedes cambiar su precio, pero no su etiqueta ni quitarlo.
        </p>
      )}
      <label className={estilos.opcion}>
        <input
          type="checkbox"
          checked={celda.pasillo}
          disabled={celda.ocupado}
          onChange={(e) => onPasillo(e.target.checked)}
        />
        Es pasillo
      </label>
      {!celda.pasillo && (
        <>
          <Entrada
            id="lugar-etiqueta"
            etiqueta="Etiqueta"
            valor={celda.etiqueta}
            error={errores.etiqueta}
            onCambio={(etiqueta) => onCambio({ ...celda, etiqueta })}
            disabled={celda.ocupado}
          />
          <Entrada
            id="lugar-precio"
            etiqueta="Precio (opcional)"
            valor={celda.precio}
            error={errores.precio}
            onCambio={(precio) => onCambio({ ...celda, precio })}
            inputMode="decimal"
          />
          <p className={estilos.ayuda}>Sin precio propio, cuesta el precio base del evento.</p>
        </>
      )}
      <Mensaje texto={errores.celda} />
      <Mensaje texto={errores.id} />
    </section>
  );
}
