import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { cliente } from "./cliente";
import { ErrorApi, erroresPorCampo, mensajeDeError } from "./errores";
import type { components } from "./esquema";
import { useGuardar } from "./guardado";
import { conRed } from "./sesion";

export type Gasto = components["schemas"]["Gasto"];
export type Gastos = components["schemas"]["Gastos"];
export type AgregarGasto = components["schemas"]["AgregarGasto"];
export type EditarGasto = components["schemas"]["PatchedEditarGasto"];

export const claveGastos = (id: number) => ["eventos", id, "gastos"] as const;
/** Una sola para agregar, editar y anular: al volver a la pantalla se miran juntos. */
export const claveGuardarGastos = (id: number) => ["eventos", id, "gastos", "guardar"] as const;

/** Un error al agregar o editar. El 409 dice cómo está guardado el gasto. */
export class ErrorGasto extends ErrorApi {
  readonly guardado: Gasto | null;

  constructor(status: number, cuerpo: unknown) {
    super(status, mensajeDeError(status, cuerpo), erroresPorCampo(cuerpo));
    const conflicto = status === 409 ? (cuerpo as components["schemas"]["ConflictoGasto"]) : null;
    this.guardado = conflicto?.gasto ?? null;
  }
}

const consultaGastos = (id: number) => ({
  queryKey: claveGastos(id),
  queryFn: () =>
    conRed(async (): Promise<Gastos | null> => {
      const { data, error, response } = await cliente.GET("/api/admin/eventos/{id}/gastos/", {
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

/** Los gastos vigentes de un evento y su total, o `null` si no existe o no es de la cuenta. */
export function useGastos(id: number) {
  return useQuery(consultaGastos(id));
}

/** Vuelve a leer los gastos: lo que se ve ya no es lo que hay. */
export function useRefrescarGastos(id: number) {
  const consultas = useQueryClient();
  return useCallback(() => {
    void consultas.invalidateQueries({ queryKey: claveGastos(id), exact: true });
  }, [consultas, id]);
}

// Se responde un gasto, no la lista: la respuesta no entra en ninguna consulta (nadie observa
// esta clave) y los gastos se leen de nuevo, con su total.
const guardadoDeGastos = (id: number) => ({
  clave: claveGuardarGastos(id),
  destino: () => ["eventos", id, "gastos", "respuesta"] as const,
  soloSiSeVe: true,
  releer: consultaGastos(id),
  relacionadas: [claveGastos(id)],
});

export function useAgregarGasto(id: number) {
  // Un fallo de red no es un `ErrorGasto`: quien lo lee revisa la clase.
  return useGuardar<Gasto, AgregarGasto, ErrorGasto>({
    ...guardadoDeGastos(id),
    enviar: async (datos) => {
      const { data, error, response } = await cliente.POST("/api/admin/eventos/{id}/gastos/", {
        params: { path: { id } },
        body: datos,
      });
      if (!data) {
        throw new ErrorGasto(response.status, error);
      }
      return data;
    },
  });
}

export function useEditarGasto(id: number) {
  return useGuardar<Gasto, { gasto: number; cambios: EditarGasto }, ErrorGasto>({
    ...guardadoDeGastos(id),
    enviar: async ({ gasto, cambios }) => {
      const { data, error, response } = await cliente.PATCH(
        "/api/admin/eventos/{id}/gastos/{gasto_id}/",
        { params: { path: { id, gasto_id: gasto } }, body: cambios },
      );
      if (!data) {
        throw new ErrorGasto(response.status, error);
      }
      return data;
    },
  });
}

export function useAnularGasto(id: number) {
  return useGuardar<Gasto, number>({
    ...guardadoDeGastos(id),
    enviar: async (gasto) => {
      const { data, error, response } = await cliente.POST(
        "/api/admin/eventos/{id}/gastos/{gasto_id}/anular/",
        { params: { path: { id, gasto_id: gasto } } },
      );
      if (!data) {
        throw new ErrorApi(response.status, mensajeDeError(response.status, error));
      }
      return data;
    },
  });
}
