import {
  type QueryClient,
  useMutation,
  useMutationState,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useState } from "react";
import { cliente } from "./cliente";
import { ErrorApi, erroresPorCampo, mensajeDeError } from "./errores";
import type { components } from "./esquema";
import { type Cuenta, claveSesion, conRed } from "./sesion";

export type DatosCobro = components["schemas"]["DatosCobro"];
export type GuardarDatosCobro = components["schemas"]["GuardarDatosCobro"];

export const claveDatosCobro = ["datos-cobro"] as const;

const cuentaActual = (consultas: QueryClient) =>
  consultas.getQueryData<Cuenta | null>(claveSesion)?.usuario;

// Con la cuenta en la clave, ninguna ve el guardado de otra (RNF-2).
const claveGuardar = (usuario?: string) => [...claveDatosCobro, "guardar", usuario] as const;

const consultaDatosCobro = {
  queryKey: claveDatosCobro,
  queryFn: () =>
    conRed(async (): Promise<DatosCobro | null> => {
      const { data, error, response } = await cliente.GET("/api/admin/datos-cobro/");
      if (response.status === 404) {
        return null;
      }
      if (data) {
        return data;
      }
      throw new ErrorApi(response.status, mensajeDeError(response.status, error));
    }),
};

/** Los datos de cobro de la cuenta, o `null` si aún no los tiene (un 404 no es un error). */
export function useDatosCobro() {
  return useQuery(consultaDatosCobro);
}

/** Crea o reemplaza los datos de cobro. Un 400 lanza un `ErrorApi` con `campos`. */
export function useGuardarDatosCobro() {
  const consultas = useQueryClient();
  return useMutation<DatosCobro, ErrorApi, GuardarDatosCobro, { usuario?: string }>({
    mutationKey: claveGuardar(cuentaActual(consultas)),
    mutationFn: (datos) =>
      conRed(async () => {
        const { data, error, response } = await cliente.PUT("/api/admin/datos-cobro/", {
          body: datos,
        });
        if (!data) {
          throw new ErrorApi(
            response.status,
            mensajeDeError(response.status, error),
            erroresPorCampo(error),
          );
        }
        return data;
      }),
    onMutate: () => ({ usuario: cuentaActual(consultas) }),
    // Con los datos en la caché, el aviso del inicio desaparece sin otra petición.
    onSuccess: async (datos, _enviados, alEnviar) => {
      // La sesión pudo cambiar mientras se guardaba (RNF-2).
      if (cuentaActual(consultas) !== alEnviar.usuario) {
        return;
      }
      // Una lectura que salió antes puede llegar después y traer lo anterior.
      await consultas.cancelQueries({ queryKey: claveDatosCobro });
      consultas.setQueryData(claveDatosCobro, datos);
    },
    onError: async (error, _enviados, alEnviar) => {
      // Sin respuesta clara (red o 5xx) el servidor pudo haber guardado: se lee de nuevo antes de
      // dar el guardado por terminado. Un solo intento, para no retrasar el aviso de error.
      const dudoso = error.status === 0 || error.status >= 500;
      if (!dudoso || cuentaActual(consultas) !== alEnviar?.usuario) {
        return;
      }
      await consultas.cancelQueries({ queryKey: claveDatosCobro });
      // Si la lectura también falla, queda lo que ya había.
      await consultas
        .fetchQuery({ ...consultaDatosCobro, staleTime: 0, retry: false, networkMode: "always" })
        .catch(() => {});
    },
  });
}

/** Cómo va el guardado que ya estaba en curso al abrir la pantalla: se envió en una visita
 * anterior. Uno que se envíe desde ahora no cuenta, porque su formulario sigue montado. */
export function useGuardadoPrevio() {
  const consultas = useQueryClient();
  const [previo] = useState(() =>
    consultas
      .getMutationCache()
      .find({ mutationKey: claveGuardar(cuentaActual(consultas)), status: "pending" }),
  );
  const [estado] = useMutationState({
    filters: { predicate: (guardado) => guardado === previo },
    select: (guardado) => guardado.state.status,
  });
  // La caché suelta los guardados terminados; el objeto conserva cómo acabó.
  return estado ?? previo?.state.status;
}
