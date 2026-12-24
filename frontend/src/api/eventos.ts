import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { cliente } from "./cliente";
import { ErrorApi, erroresPorCampo, mensajeDeError } from "./errores";
import type { components } from "./esquema";
import { conRed } from "./sesion";

export type Evento = components["schemas"]["Evento"];
export type CrearEvento = components["schemas"]["CrearEvento"];
export type EditarEvento = components["schemas"]["PatchedEditarEvento"];
export type AccionEvento = "publicar" | "pausar" | "reanudar" | "cerrar";

export const claveEventos = ["eventos"] as const;
export const claveEvento = (id: number) => ["eventos", id] as const;

/** Mis eventos, en el orden que da el servidor. */
export function useEventos() {
  return useQuery({
    queryKey: claveEventos,
    queryFn: () =>
      conRed(async (): Promise<Evento[]> => {
        const { data, error, response } = await cliente.GET("/api/admin/eventos/");
        if (!data) {
          throw new ErrorApi(response.status, mensajeDeError(response.status, error));
        }
        return data;
      }),
  });
}

/** Un evento, o `null` si no existe o no es de la cuenta (un 404 no es un error). */
export function useEvento(id: number, activo = true) {
  return useQuery({
    queryKey: claveEvento(id),
    enabled: activo,
    queryFn: () =>
      conRed(async (): Promise<Evento | null> => {
        const { data, error, response } = await cliente.GET("/api/admin/eventos/{id}/", {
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

export function useCrearEvento() {
  const consultas = useQueryClient();
  return useMutation<Evento, ErrorApi, CrearEvento>({
    mutationFn: (datos) =>
      conRed(async () => {
        const { data, error, response } = await cliente.POST("/api/admin/eventos/", {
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
    onSuccess: (evento) => {
      consultas.setQueryData(claveEvento(evento.id), evento);
      return consultas.invalidateQueries({ queryKey: claveEventos, exact: true });
    },
  });
}

export function useEditarEvento(id: number) {
  const consultas = useQueryClient();
  return useMutation<Evento, ErrorApi, EditarEvento>({
    mutationFn: (datos) =>
      conRed(async () => {
        const { data, error, response } = await cliente.PATCH("/api/admin/eventos/{id}/", {
          params: { path: { id } },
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
    onSuccess: (evento) => {
      consultas.setQueryData(claveEvento(id), evento);
      return consultas.invalidateQueries({ queryKey: claveEventos, exact: true });
    },
  });
}

const RUTAS_ACCION = {
  publicar: "/api/admin/eventos/{id}/publicar/",
  pausar: "/api/admin/eventos/{id}/pausar/",
  reanudar: "/api/admin/eventos/{id}/reanudar/",
  cerrar: "/api/admin/eventos/{id}/cerrar/",
} as const;

/** Publicar, pausar, reanudar o cerrar apartados. Un 400 al publicar trae `campos` con lo que falta. */
export function useAccionEvento(id: number) {
  const consultas = useQueryClient();
  return useMutation<Evento, ErrorApi, AccionEvento>({
    mutationFn: (accion) =>
      conRed(async () => {
        const { data, error, response } = await cliente.POST(RUTAS_ACCION[accion], {
          params: { path: { id } },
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
    onSuccess: (evento) => {
      consultas.setQueryData(claveEvento(id), evento);
      return consultas.invalidateQueries({ queryKey: claveEventos, exact: true });
    },
  });
}
