import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { cliente } from "./cliente";
import { ErrorApi, erroresPorCampo, mensajeDeError } from "./errores";
import type { components } from "./esquema";
import { conRed } from "./sesion";

export type DatosCobro = components["schemas"]["DatosCobro"];
export type GuardarDatosCobro = components["schemas"]["GuardarDatosCobro"];

export const claveDatosCobro = ["datos-cobro"] as const;

/** Los datos de cobro de la cuenta, o `null` si aún no los tiene (un 404 no es un error). */
export function useDatosCobro() {
  return useQuery({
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
  });
}

/** Crea o reemplaza los datos de cobro. Un 400 lanza un `ErrorApi` con `campos`. */
export function useGuardarDatosCobro() {
  const consultas = useQueryClient();
  return useMutation<DatosCobro, ErrorApi, GuardarDatosCobro>({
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
    // Con los datos en la caché, el aviso del inicio desaparece sin otra petición.
    onSuccess: (datos) => consultas.setQueryData(claveDatosCobro, datos),
  });
}
