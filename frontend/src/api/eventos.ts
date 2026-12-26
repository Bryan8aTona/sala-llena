import { useQuery } from "@tanstack/react-query";
import { cliente } from "./cliente";
import { ErrorApi, erroresPorCampo, mensajeDeError } from "./errores";
import type { components } from "./esquema";
import { useGuardar } from "./guardado";
import { conRed } from "./sesion";

export type Evento = components["schemas"]["Evento"];
export type CrearEvento = components["schemas"]["CrearEvento"];
export type EditarEvento = components["schemas"]["PatchedEditarEvento"];
export type AccionEvento = "publicar" | "pausar" | "reanudar" | "cerrar";

export const claveEventos = ["eventos"] as const;
export const claveEvento = (id: number) => ["eventos", id] as const;

const consultaEventos = {
  queryKey: claveEventos,
  queryFn: () =>
    conRed(async (): Promise<Evento[]> => {
      const { data, error, response } = await cliente.GET("/api/admin/eventos/");
      if (!data) {
        throw new ErrorApi(response.status, mensajeDeError(response.status, error));
      }
      return data;
    }),
};

/** Mis eventos, en el orden que da el servidor. */
export function useEventos() {
  return useQuery(consultaEventos);
}

const consultaEvento = (id: number) => ({
  queryKey: claveEvento(id),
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

/** Un evento, o `null` si no existe o no es de la cuenta (un 404 no es un error). */
export function useEvento(id: number) {
  return useQuery(consultaEvento(id));
}

/** El evento que responde un guardado, o el `ErrorApi` que dice qué corregir. */
function eventoGuardado({
  data,
  error,
  response,
}: {
  data?: Evento;
  error?: unknown;
  response: Response;
}): Evento {
  if (!data) {
    throw new ErrorApi(
      response.status,
      mensajeDeError(response.status, error),
      erroresPorCampo(error),
    );
  }
  return data;
}

export function useCrearEvento() {
  return useGuardar<Evento, CrearEvento>({
    clave: claveEventos,
    enviar: async (datos) =>
      eventoGuardado(await cliente.POST("/api/admin/eventos/", { body: datos })),
    destino: (evento) => claveEvento(evento.id),
    relacionadas: [claveEventos],
  });
}

/** Propia: con `claveEventos`, «Crear evento» tomaría el duplicado como suyo y lo abriría. */
export const claveDuplicar = ["eventos", "duplicar"] as const;

/** Duplica el evento con ese `id` (RN-6) y responde el borrador nuevo. */
export function useDuplicarEvento() {
  return useGuardar<Evento, number>({
    clave: claveDuplicar,
    enviar: async (id) =>
      eventoGuardado(
        await cliente.POST("/api/admin/eventos/{id}/duplicar/", { params: { path: { id } } }),
      ),
    destino: (evento) => claveEvento(evento.id),
    releer: consultaEventos,
    releidaBasta: true,
    relacionadas: [claveEventos],
  });
}

// Editar y las acciones comparten la clave: el formulario depende de los dos.
const guardadoDeEvento = (id: number) => ({
  clave: claveEvento(id),
  destino: () => claveEvento(id),
  releer: consultaEvento(id),
  relacionadas: [claveEventos],
});

export function useEditarEvento(id: number) {
  return useGuardar<Evento, EditarEvento>({
    ...guardadoDeEvento(id),
    enviar: async (datos) =>
      eventoGuardado(
        await cliente.PATCH("/api/admin/eventos/{id}/", {
          params: { path: { id } },
          body: datos,
        }),
      ),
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
  return useGuardar<Evento, AccionEvento>({
    ...guardadoDeEvento(id),
    enviar: async (accion) =>
      eventoGuardado(await cliente.POST(RUTAS_ACCION[accion], { params: { path: { id } } })),
  });
}
