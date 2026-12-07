import createClient, { type Middleware } from "openapi-fetch";
import type { paths } from "./esquema";

const RUTA_SESION = "/api/admin/sesion/";
const METODOS_SEGUROS = new Set(["GET", "HEAD", "OPTIONS"]);

/** Token CSRF de la cookie. Se lee en cada petición: Django lo rota al iniciar sesión. */
function leerTokenCsrf(): string | null {
  const par = document.cookie.split("; ").find((cookie) => cookie.startsWith("csrftoken="));
  return par ? decodeURIComponent(par.slice("csrftoken=".length)) : null;
}

let alExpirar: (() => void) | null = null;

/** Registra qué hacer cuando una ruta de administración responde 401 (la sesión caducó). */
export function alExpirarSesion(funcion: (() => void) | null): void {
  alExpirar = funcion;
}

const middleware: Middleware = {
  async onRequest({ request }) {
    if (METODOS_SEGUROS.has(request.method)) {
      return request;
    }
    let token = leerTokenCsrf();
    if (!token) {
      // El GET de la sesión siempre deja la cookie `csrftoken`, también con 401.
      await globalThis.fetch(new Request(new URL(RUTA_SESION, location.origin)));
      token = leerTokenCsrf();
    }
    if (token) {
      request.headers.set("X-CSRFToken", token);
    }
    return request;
  },
  onResponse({ request, response }) {
    if (response.status === 401 && new URL(request.url).pathname !== RUTA_SESION) {
      alExpirar?.();
    }
    return response;
  },
};

export const cliente = createClient<paths>({
  // Misma origen que la SPA (ADR 0001); `Request` exige una URL absoluta.
  baseUrl: location.origin,
  credentials: "same-origin",
  // Se resuelve en cada llamada para que las pruebas puedan sustituir `fetch`.
  fetch: (peticion) => globalThis.fetch(peticion),
});
cliente.use(middleware);
