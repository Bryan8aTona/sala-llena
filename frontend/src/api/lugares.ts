import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { cliente } from "./cliente";
import { ErrorApi, erroresPorCampo, mensajeDeError } from "./errores";
import type { components } from "./esquema";
import { claveEvento, claveEventos } from "./eventos";
import { conRed } from "./sesion";

export type Lugares = components["schemas"]["Lugares"];
export type ConfigurarLugares = components["schemas"]["ConfigurarLugares"];

export const claveLugares = (id: number) => ["eventos", id, "lugares"] as const;

/** Un 400 de lugares: además de `campos`, los errores de cada lugar, en el orden enviado. */
export class ErrorLugares extends ErrorApi {
  readonly porLugar: Record<string, string>[];

  constructor(status: number, cuerpo: unknown) {
    const lista = (cuerpo as { lugares?: unknown } | null | undefined)?.lugares;
    const porLugar = Array.isArray(lista) ? lista.map(erroresPorCampo) : [];
    const marcados = porLugar.some((fallas) => Object.keys(fallas).length > 0);
    super(
      status,
      marcados ? "Revisa los lugares marcados." : mensajeDeError(status, cuerpo),
      erroresPorCampo(cuerpo),
    );
    this.porLugar = porLugar;
  }
}

/** Los lugares de un evento, o `null` si no existe o no es de la cuenta. */
export function useLugares(id: number) {
  return useQuery({
    queryKey: claveLugares(id),
    // El editor copia lo que llega: cada vez que se abre pide lo actual.
    gcTime: 0,
    queryFn: () =>
      conRed(async (): Promise<Lugares | null> => {
        const { data, error, response } = await cliente.GET("/api/admin/eventos/{id}/lugares/", {
          params: { path: { id } },
        });
        if (response.status === 404) {
          return null;
        }
        if (!data) {
          throw new ErrorApi(response.status, mensajeDeError(response.status, error));
        }
        return data;
      }),
  });
}

export function useGuardarLugares(id: number) {
  const consultas = useQueryClient();
  return useMutation<Lugares, ErrorApi, ConfigurarLugares>({
    mutationFn: (datos) =>
      conRed(async () => {
        const { data, error, response } = await cliente.PUT("/api/admin/eventos/{id}/lugares/", {
          params: { path: { id } },
          body: datos,
        });
        if (!data) {
          throw new ErrorLugares(response.status, error);
        }
        return data;
      }),
    onSuccess: (lugares) => {
      consultas.setQueryData(claveLugares(id), lugares);
      // La modalidad también sale en el evento.
      return Promise.all([
        consultas.invalidateQueries({ queryKey: claveEvento(id), exact: true }),
        consultas.invalidateQueries({ queryKey: claveEventos, exact: true }),
      ]);
    },
  });
}
