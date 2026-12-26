import { useQuery } from "@tanstack/react-query";
import { cliente } from "./cliente";
import { ErrorApi, erroresPorCampo, mensajeDeError } from "./errores";
import type { components } from "./esquema";
import { useGuardar } from "./guardado";
import { conRed } from "./sesion";

export type DatosCobro = components["schemas"]["DatosCobro"];
export type GuardarDatosCobro = components["schemas"]["GuardarDatosCobro"];

export const claveDatosCobro = ["datos-cobro"] as const;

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
  return useGuardar<DatosCobro, GuardarDatosCobro>({
    clave: claveDatosCobro,
    enviar: async (datos) => {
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
    },
    // Con los datos en la caché, el aviso del inicio desaparece sin otra petición.
    destino: () => claveDatosCobro,
    releer: consultaDatosCobro,
  });
}
