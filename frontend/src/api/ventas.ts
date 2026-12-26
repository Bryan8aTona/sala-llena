import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { cliente } from "./cliente";
import { ErrorApi, erroresPorCampo, mensajeDeError } from "./errores";
import type { components } from "./esquema";
import { useGuardar } from "./guardado";
import { claveLugares } from "./lugares";
import { conRed } from "./sesion";

export type Venta = components["schemas"]["Venta"];
export type RegistrarVenta = components["schemas"]["RegistrarVenta"];

export const claveVentas = (id: number) => ["eventos", id, "ventas"] as const;
export const claveAnular = (id: number) => ["eventos", id, "ventas", "anular"] as const;

/** Un UUID v4 por intento. Sin `crypto.randomUUID`, que solo existe en contextos seguros: por HTTP
 * en la red local la pantalla no abriría. */
export function nuevaClave(): string {
  const hex = Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte, i) => {
    // Los bits que dicen la versión (4) y la variante del UUID.
    const valor = i === 6 ? (byte & 0x0f) | 0x40 : i === 8 ? (byte & 0x3f) | 0x80 : byte;
    return valor.toString(16).padStart(2, "0");
  }).join("");
  return hex.replace(/^(.{8})(.{4})(.{4})(.{4})/, "$1-$2-$3-$4-");
}

/** Un error al registrar. El 409 dice qué lugares están ocupados o, si la clave ya es de una
 * venta con otros datos, cuál es. */
export class ErrorVenta extends ErrorApi {
  readonly ocupados: number[];
  readonly previa: Venta | null;

  constructor(status: number, cuerpo: unknown) {
    super(status, mensajeDeError(status, cuerpo), erroresPorCampo(cuerpo));
    const conflicto = status === 409 ? (cuerpo as components["schemas"]["ConflictoVenta"]) : null;
    this.ocupados = conflicto?.lugares ?? [];
    this.previa = conflicto?.venta ?? null;
  }
}

const consultaVentas = (id: number) => ({
  queryKey: claveVentas(id),
  queryFn: () =>
    conRed(async (): Promise<Venta[] | null> => {
      const { data, error, response } = await cliente.GET("/api/admin/eventos/{id}/ventas/", {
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

/** Las ventas vigentes de un evento, o `null` si no existe o no es de la cuenta. */
export function useVentas(id: number) {
  return useQuery(consultaVentas(id));
}

/** Vuelve a leer las ventas y los lugares: lo que se ve ya no es lo que hay. */
export function useRefrescarVentas(id: number) {
  const consultas = useQueryClient();
  return useCallback(() => {
    for (const queryKey of [claveVentas(id), claveLugares(id)]) {
      void consultas.invalidateQueries({ queryKey, exact: true });
    }
  }, [consultas, id]);
}

// Vender y anular responden una venta, no la lista: la respuesta no entra en ninguna consulta
// (nadie observa esta clave) y se leen de nuevo las ventas y los lugares.
const guardadoDeVentas = (id: number) => ({
  destino: () => ["eventos", id, "ventas", "respuesta"] as const,
  soloSiSeVe: true,
  releer: consultaVentas(id),
  relacionadas: [claveVentas(id), claveLugares(id)],
});

export function useRegistrarVenta(id: number) {
  // Un fallo de red no es un `ErrorVenta`: quien lo lee revisa la clase.
  return useGuardar<Venta, RegistrarVenta>({
    ...guardadoDeVentas(id),
    clave: claveVentas(id),
    enviar: async (datos) => {
      const { data, error, response } = await cliente.POST("/api/admin/eventos/{id}/ventas/", {
        params: { path: { id } },
        body: datos,
      });
      if (!data) {
        throw new ErrorVenta(response.status, error);
      }
      return data;
    },
  });
}

export function useAnularVenta(id: number) {
  return useGuardar<Venta, number>({
    ...guardadoDeVentas(id),
    clave: claveAnular(id),
    enviar: async (venta) => {
      const { data, error, response } = await cliente.POST(
        "/api/admin/eventos/{id}/ventas/{venta_id}/anular/",
        { params: { path: { id, venta_id: venta } } },
      );
      if (!data) {
        throw new ErrorApi(response.status, mensajeDeError(response.status, error));
      }
      return data;
    },
  });
}
