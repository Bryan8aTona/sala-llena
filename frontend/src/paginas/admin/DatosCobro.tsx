import { type FormEvent, type RefObject, useRef, useState } from "react";
import { type DatosCobro as Datos, useDatosCobro, useGuardarDatosCobro } from "../../api/cobro";
import estilos from "./DatosCobro.module.css";

type Campo = keyof Datos;
const CAMPOS: Campo[] = ["banco", "titular", "cuenta_o_clabe", "instrucciones"];
const VACIOS: Datos = { banco: "", titular: "", cuenta_o_clabe: "", instrucciones: "" };

/** Los datos de cobro de la cuenta: lo que verá quien compra después de apartar (RN-3). */
export function DatosCobro() {
  const datos = useDatosCobro();

  return (
    <section className={estilos.pagina}>
      <h1>Datos de cobro</h1>
      <p className={estilos.intro}>Quien compra los verá después de apartar.</p>
      {datos.isPending && <p role="status">Cargando…</p>}
      {/* Si un refetch falla pero ya hay datos, se conserva el formulario. */}
      {datos.isError && datos.data === undefined && <p role="alert">{datos.error.message}</p>}
      {/* Se monta con los datos ya cargados: sin efectos para copiarlos al formulario. */}
      {datos.data !== undefined && <Formulario inicial={datos.data ?? VACIOS} />}
    </section>
  );
}

function Formulario({ inicial }: { inicial: Datos }) {
  const guardar = useGuardarDatosCobro();
  const [valores, setValores] = useState<Datos>({
    banco: inicial.banco,
    titular: inicial.titular,
    cuenta_o_clabe: inicial.cuenta_o_clabe,
    instrucciones: inicial.instrucciones,
  });
  const [guardado, setGuardado] = useState(false);
  const banco = useRef<HTMLInputElement>(null);
  const titular = useRef<HTMLInputElement>(null);
  const cuenta = useRef<HTMLInputElement>(null);
  const instrucciones = useRef<HTMLTextAreaElement>(null);
  const referencias: Record<Campo, RefObject<HTMLInputElement | HTMLTextAreaElement | null>> = {
    banco,
    titular,
    cuenta_o_clabe: cuenta,
    instrucciones,
  };

  const errores = guardar.error?.campos ?? {};
  // Un error sin campo conocido (red, 500, 403…) va arriba del botón.
  const hayErrorDeCampo = CAMPOS.some((campo) => errores[campo]);

  function cambiar(campo: Campo, valor: string) {
    setValores((actuales) => ({ ...actuales, [campo]: valor }));
    setGuardado(false);
  }

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    setGuardado(false);
    guardar.mutate(valores, {
      onSuccess: (datos) => {
        setValores({
          banco: datos.banco,
          titular: datos.titular,
          cuenta_o_clabe: datos.cuenta_o_clabe,
          instrucciones: datos.instrucciones,
        });
        setGuardado(true);
      },
      onError: (error) => {
        const primero = CAMPOS.find((campo) => error.campos[campo]);
        if (primero) {
          referencias[primero].current?.focus();
        }
      },
    });
  }

  function propiedades(campo: Campo, conAyuda = false) {
    const error = errores[campo];
    const descritoPor = [conAyuda ? `${campo}-ayuda` : null, error ? `${campo}-error` : null]
      .filter(Boolean)
      .join(" ");
    return {
      id: campo,
      name: campo,
      className: estilos.entrada,
      value: valores[campo],
      "aria-invalid": error ? true : undefined,
      "aria-describedby": descritoPor || undefined,
    };
  }

  function mensaje(campo: Campo) {
    const error = errores[campo];
    return error ? (
      <p className={estilos.errorCampo} id={`${campo}-error`}>
        {error}
      </p>
    ) : null;
  }

  return (
    <form className={estilos.formulario} onSubmit={enviar} noValidate>
      <div className={estilos.campo}>
        <label htmlFor="banco">Banco</label>
        <input
          {...propiedades("banco")}
          ref={banco}
          onChange={(e) => cambiar("banco", e.target.value)}
          autoComplete="off"
        />
        {mensaje("banco")}
      </div>
      <div className={estilos.campo}>
        <label htmlFor="titular">Titular de la cuenta</label>
        <input
          {...propiedades("titular")}
          ref={titular}
          onChange={(e) => cambiar("titular", e.target.value)}
          autoComplete="name"
        />
        {mensaje("titular")}
      </div>
      <div className={estilos.campo}>
        <label htmlFor="cuenta_o_clabe">Cuenta, tarjeta o CLABE</label>
        <input
          {...propiedades("cuenta_o_clabe", true)}
          ref={cuenta}
          onChange={(e) => cambiar("cuenta_o_clabe", e.target.value)}
          inputMode="numeric"
          autoComplete="off"
        />
        <p className={estilos.ayuda} id="cuenta_o_clabe-ayuda">
          Cuenta de 10 u 11 dígitos, tarjeta de 16 o CLABE de 18. Puedes usar espacios o guiones.
        </p>
        {mensaje("cuenta_o_clabe")}
      </div>
      <div className={estilos.campo}>
        <label htmlFor="instrucciones">Instrucciones (opcional)</label>
        <textarea
          {...propiedades("instrucciones", true)}
          ref={instrucciones}
          onChange={(e) => cambiar("instrucciones", e.target.value)}
          rows={4}
        />
        <p className={estilos.ayuda} id="instrucciones-ayuda">
          Por ejemplo: escribe tu referencia en el concepto. Hasta 500 caracteres.
        </p>
        {mensaje("instrucciones")}
      </div>
      {guardar.error && !hayErrorDeCampo && (
        <p className={estilos.error} role="alert">
          {guardar.error.message}
        </p>
      )}
      {guardado && (
        <p className={estilos.aviso} role="status">
          Guardamos tus datos de cobro.
        </p>
      )}
      <button className={estilos.boton} type="submit" disabled={guardar.isPending}>
        {guardar.isPending ? "Guardando…" : "Guardar"}
      </button>
    </form>
  );
}
