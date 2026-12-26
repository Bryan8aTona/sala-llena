import {
  type Mutation,
  type QueryClient,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { alExpirarSesion, cliente } from "./cliente";
import { ErrorApi, errorDeRed, mensajeDeError } from "./errores";
import type { components } from "./esquema";

export type Cuenta = components["schemas"]["CuentaSesion"];

export const claveSesion = ["sesion"] as const;
/** Encabeza la clave de todo guardado; le sigue el usuario que lo envió. */
export const CLAVE_GUARDADOS = "guardar";
/** Lo que un guardado recuerda de cuando se envió. `avisado`: su fallo ya se mostró. */
export type AlEnviar = { usuario?: string; avisado: boolean };

/** Ejecuta una llamada al servidor y convierte un fallo de red en un `ErrorApi` en español. */
export async function conRed<T>(llamada: () => Promise<T>): Promise<T> {
  try {
    return await llamada();
  } catch (error) {
    throw error instanceof ErrorApi ? error : errorDeRed();
  }
}

/** La cuenta de la sesión actual, o `null` si no hay sesión (un 401 no es un error). */
export function useSesion() {
  return useQuery({
    queryKey: claveSesion,
    staleTime: Number.POSITIVE_INFINITY,
    retry: false,
    queryFn: () =>
      conRed(async (): Promise<Cuenta | null> => {
        const { data, error, response } = await cliente.GET("/api/admin/sesion/");
        if (response.status === 401) {
          return null;
        }
        if (data) {
          return data;
        }
        throw new ErrorApi(response.status, mensajeDeError(response.status, error));
      }),
  });
}

/** Borra lo enviado y lo respondido de un guardado terminado (la CLABE, por ejemplo). Si falló sin
 * que nadie lo viera, en su lugar queda solo la marca para avisar. */
export function olvidarGuardado<TDatos, TError, TVariables, TAlEnviar>(
  consultas: QueryClient,
  guardado: Mutation<TDatos, TError, TVariables, TAlEnviar>,
  fallo: boolean,
): void {
  const guardados = consultas.getMutationCache();
  const alEnviar = guardado.state.context as AlEnviar | undefined;
  guardados.remove(guardado);
  if (!fallo || !alEnviar || alEnviar.avisado) {
    return;
  }
  guardados.build(
    consultas,
    { mutationKey: guardado.options.mutationKey, gcTime: Number.POSITIVE_INFINITY },
    {
      ...guardado.state,
      status: "error",
      context: { ...alEnviar },
      variables: undefined,
      data: undefined,
      error: null,
      failureReason: null,
    },
  );
}

/** Si el servidor dice que la sesión caducó, las rutas protegidas mandan a entrar. */
export function conectarExpiracion(consultas: QueryClient): void {
  alExpirarSesion(() => {
    consultas.setQueryData(claveSesion, null);
    // Lo que sigue en curso se olvida al terminar.
    const guardados = consultas.getMutationCache().findAll({ mutationKey: [CLAVE_GUARDADOS] });
    for (const guardado of guardados) {
      if (guardado.state.status !== "pending") {
        olvidarGuardado(consultas, guardado, guardado.state.status === "error");
      }
    }
  });
}

/** Al cambiar de sesión se borra la caché: nadie ve datos de la cuenta anterior. */
function reemplazarSesion(consultas: QueryClient, cuenta: Cuenta | null) {
  // `clear()` soltaría a quienes observan la sesión; se borra todo lo demás.
  consultas.removeQueries({ predicate: (consulta) => consulta.queryKey[0] !== claveSesion[0] });
  // Tampoco queda en memoria lo que otra cuenta guardó (la CLABE, por ejemplo).
  const guardados = consultas.getMutationCache();
  for (const guardado of guardados.findAll({ mutationKey: [CLAVE_GUARDADOS] })) {
    const ajeno = guardado.options.mutationKey?.[1] !== cuenta?.usuario;
    if (ajeno && guardado.state.status !== "pending") {
      guardados.remove(guardado);
    }
  }
  consultas.setQueryData(claveSesion, cuenta);
}

export function useIniciarSesion() {
  const consultas = useQueryClient();
  return useMutation({
    mutationFn: (credenciales: { usuario: string; contrasena: string }) =>
      conRed(async () => {
        const { data, error, response } = await cliente.POST("/api/admin/sesion/", {
          body: credenciales,
        });
        if (!data) {
          throw new ErrorApi(response.status, mensajeDeError(response.status, error));
        }
        return data;
      }),
    onSuccess: (cuenta) => reemplazarSesion(consultas, cuenta),
  });
}

export function useCerrarSesion() {
  const consultas = useQueryClient();
  return useMutation({
    mutationFn: () =>
      conRed(async () => {
        const { error, response } = await cliente.DELETE("/api/admin/sesion/");
        // Un 401 significa que la sesión ya no existía: el resultado es el mismo.
        if (!response.ok && response.status !== 401) {
          throw new ErrorApi(response.status, mensajeDeError(response.status, error));
        }
      }),
    onSuccess: () => reemplazarSesion(consultas, null),
  });
}
