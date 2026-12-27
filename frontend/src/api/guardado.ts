// Cómo escriben la caché los guardados, para que todos lo hagan igual: datos de cobro, evento y
// lugares.
import {
  hashKey,
  type QueryClient,
  type QueryKey,
  useMutation,
  useMutationState,
  useQueryClient,
} from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";
import type { ErrorApi } from "./errores";
import {
  type AlEnviar,
  CLAVE_GUARDADOS,
  type Cuenta,
  claveSesion,
  conRed,
  olvidarGuardado,
} from "./sesion";

const cuentaActual = (consultas: QueryClient) =>
  consultas.getQueryData<Cuenta | null>(claveSesion)?.usuario;

// Con la cuenta en la clave, ninguna ve el guardado de otra (RNF-2).
const claveGuardar = (clave: QueryKey, usuario?: string) => [CLAVE_GUARDADOS, usuario, ...clave];

/** Sin respuesta clara (red o 5xx): el servidor pudo haber guardado. */
export const esDudoso = (error: ErrorApi) => error.status === 0 || error.status >= 500;

type Guardado<TDatos, TVariables> = {
  /** Qué se guarda: con ella lo encuentra `useGuardadoPrevio`. */
  clave: QueryKey;
  enviar: (variables: TVariables) => Promise<TDatos>;
  /** En qué consulta queda la respuesta. */
  destino: (datos: TDatos) => QueryKey;
  /** La lectura que dice cómo quedó un guardado sin respuesta clara. */
  releer?: { queryKey: QueryKey; queryFn: () => Promise<unknown> };
  /** Otras consultas que el guardado deja viejas. */
  relacionadas?: QueryKey[];
  /** Ante la duda, lo que `releer` sí leyó no se pide otra vez: si esa segunda lectura fallara,
   * el aviso diría que no se pudo actualizar. */
  releidaBasta?: boolean;
  /** La respuesta solo se conserva si alguien está viendo la consulta. */
  soloSiSeVe?: boolean;
};

export function useGuardar<TDatos, TVariables, TError extends ErrorApi = ErrorApi>({
  clave,
  enviar,
  destino,
  releer,
  relacionadas = [],
  releidaBasta = false,
  soloSiSeVe = false,
}: Guardado<TDatos, TVariables>) {
  const consultas = useQueryClient();
  const seConserva = (queryKey: QueryKey) =>
    !soloSiSeVe || (consultas.getQueryCache().find({ queryKey })?.isActive() ?? false);
  const invalidar = (menos?: QueryKey) =>
    Promise.all(
      relacionadas
        .filter((queryKey) => !menos || hashKey(queryKey) !== hashKey(menos))
        .map((queryKey) => consultas.invalidateQueries({ queryKey, exact: true })),
    );

  const guardado = useMutation<TDatos, TError | ErrorApi, TVariables, AlEnviar>({
    mutationKey: claveGuardar(clave, cuentaActual(consultas)),
    // No se descarta: un fallo se avisa aunque la persona tarde en volver.
    gcTime: Number.POSITIVE_INFINITY,
    mutationFn: (variables) => conRed(() => enviar(variables)),
    onMutate: () => ({ usuario: cuentaActual(consultas), avisado: false }),
    onSuccess: async (datos, _enviados, alEnviar) => {
      // La sesión pudo cambiar mientras se guardaba (RNF-2).
      if (cuentaActual(consultas) !== alEnviar.usuario) {
        return;
      }
      const queryKey = destino(datos);
      if (seConserva(queryKey)) {
        // Una lectura que salió antes puede llegar después y traer lo anterior.
        await consultas.cancelQueries({ queryKey, exact: true });
        consultas.setQueryData(queryKey, datos);
      }
      await invalidar();
    },
    onError: async (error, _enviados, alEnviar) => {
      // Ante la duda se lee de nuevo antes de dar el guardado por terminado. Un solo intento, para
      // no retrasar el aviso de error.
      if (!esDudoso(error) || cuentaActual(consultas) !== alEnviar?.usuario) {
        return;
      }
      let leida: QueryKey | undefined;
      if (releer && seConserva(releer.queryKey)) {
        await consultas.cancelQueries({ queryKey: releer.queryKey, exact: true });
        // Si la lectura también falla, queda lo que ya había.
        await consultas
          .fetchQuery({ ...releer, staleTime: 0, retry: false, networkMode: "always" })
          .then(() => {
            leida = releer.queryKey;
          })
          .catch(() => {});
      }
      // Sin esperarlas: sus reintentos retrasarían el aviso.
      void invalidar(releidaBasta ? leida : undefined);
    },
    onSettled: (_datos, error, _enviados, alEnviar) => {
      // Terminó con la sesión ya cambiada o caducada: lo enviado no se queda en memoria (RNF-2).
      if (cuentaActual(consultas) === alEnviar?.usuario) {
        return;
      }
      const todos = consultas.getMutationCache().getAll();
      const propio = todos.find((uno) => uno.state.context === alEnviar);
      if (propio) {
        olvidarGuardado(consultas, propio, error !== null);
      }
    },
  });

  const { isError, context } = guardado;
  // Un fallo que ya se ve en esta pantalla no se vuelve a avisar al regresar.
  useEffect(() => {
    if (isError && context) {
      context.avisado = true;
    }
  }, [isError, context]);

  return guardado;
}

/** Cómo van los guardados de `clave` que se enviaron en una visita anterior a la pantalla: los que
 * seguían en curso al abrirla y los que fallaron sin que nadie lo viera. Uno que se envíe desde
 * ahora no cuenta, porque su formulario sigue montado. */
export function useGuardadoPrevio<TDatos = unknown>(clave: QueryKey) {
  const consultas = useQueryClient();
  const [previos] = useState(() =>
    consultas
      .getMutationCache()
      .findAll({ mutationKey: claveGuardar(clave, cuentaActual(consultas)), exact: true })
      .filter(({ state }) => {
        const alEnviar = state.context as AlEnviar | undefined;
        return state.status === "pending" || (state.status === "error" && !alEnviar?.avisado);
      }),
  );
  const estados = useMutationState({
    filters: { predicate: (guardado) => previos.some((previo) => previo === guardado) },
    select: (guardado) => guardado.state,
  });
  const estado = (["pending", "error", "success"] as const).find((uno) =>
    estados.some((guardado) => guardado.status === uno),
  );

  const darPorAvisado = useCallback(() => {
    for (const { state } of previos) {
      if (state.status === "error" && state.context) {
        (state.context as AlEnviar).avisado = true;
      }
    }
  }, [previos]);

  const datos = estados.find((guardado) => guardado.status === "success")?.data;
  const error = estados.find((guardado) => guardado.status === "error")?.error;
  return {
    estado,
    /** Sin conexión, todavía no sale: se enviará al volver. */
    enPausa: estados.some((guardado) => guardado.isPaused),
    datos: datos as TDatos | undefined,
    /** El del fallo; no está si la sesión caducó, porque se borra con lo enviado. */
    error: (error ?? undefined) as ErrorApi | undefined,
    /** Si hay un fallo que avisar; lo llama con `useAviso` quien pinta el aviso. */
    avisar: estado === "error" ? darPorAvisado : undefined,
  };
}

/** Si toca avisar de un fallo anterior. Desde que el componente que lo llama se pinta, cuenta como
 * avisado: mientras la pantalla carga, todavía no. */
export function useAviso(avisar: (() => void) | undefined): boolean {
  useEffect(() => avisar?.(), [avisar]);
  return avisar !== undefined;
}
