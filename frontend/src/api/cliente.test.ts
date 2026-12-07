import { afterEach, expect, test, vi } from "vitest";
import { ponerCookieCsrf, servidorFalso } from "../pruebas/servidor";
import { alExpirarSesion, cliente } from "./cliente";

afterEach(() => {
  vi.unstubAllGlobals();
  ponerCookieCsrf(null);
  alExpirarSesion(null);
});

// RNF-2/ADR 0007: Django exige el token CSRF en toda petición que modifica.
test("manda X-CSRFToken en las peticiones que modifican", async () => {
  ponerCookieCsrf("token-1");
  const { peticiones } = servidorFalso({ "DELETE /api/admin/sesion/": { status: 204 } });
  await cliente.DELETE("/api/admin/sesion/");
  expect(peticiones.at(-1)?.csrf).toBe("token-1");
});

test("no manda el token en un GET", async () => {
  ponerCookieCsrf("token-1");
  const { peticiones } = servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: { usuario: "ana", nombre: "Ana" } },
  });
  await cliente.GET("/api/admin/sesion/");
  expect(peticiones[0]?.csrf).toBeNull();
});

test("lee la cookie en cada petición: usa el token nuevo tras rotar", async () => {
  const { peticiones } = servidorFalso({ "DELETE /api/admin/sesion/": { status: 204 } });
  ponerCookieCsrf("viejo");
  await cliente.DELETE("/api/admin/sesion/");
  ponerCookieCsrf("nuevo");
  await cliente.DELETE("/api/admin/sesion/");
  expect(peticiones.map((p) => p.csrf)).toEqual(["viejo", "nuevo"]);
});

test("sin cookie, pide primero el token con un GET y luego modifica", async () => {
  const { peticiones } = servidorFalso({
    "GET /api/admin/sesion/": () => {
      ponerCookieCsrf("recien-llegado");
      return { status: 401, cuerpo: { detail: "Inicia sesión para continuar." } };
    },
    "POST /api/admin/sesion/": { status: 200, cuerpo: { usuario: "ana", nombre: "Ana" } },
  });
  await cliente.POST("/api/admin/sesion/", { body: { usuario: "ana", contrasena: "x" } });
  expect(peticiones.map((p) => `${p.metodo} ${p.csrf}`)).toEqual([
    "GET null",
    "POST recien-llegado",
  ]);
});

test("avisa cuando una ruta que no es la sesión responde 401", async () => {
  const aviso = vi.fn();
  alExpirarSesion(aviso);
  servidorFalso({ "DELETE /api/admin/sesion/": { status: 401, cuerpo: { detail: "x" } } });
  ponerCookieCsrf("t");
  await cliente.DELETE("/api/admin/sesion/");
  // La propia ruta de sesión responde 401 de forma normal: no cuenta como sesión expirada.
  expect(aviso).not.toHaveBeenCalled();
});

test("avisa cuando otra ruta de administración responde 401", async () => {
  const aviso = vi.fn();
  alExpirarSesion(aviso);
  servidorFalso({ "GET /api/admin/eventos/": { status: 401, cuerpo: { detail: "x" } } });
  // Todavía no hay otras rutas en el contrato; el cast se quita cuando #14 las agregue.
  await cliente.GET("/api/admin/eventos/" as never);
  expect(aviso).toHaveBeenCalledOnce();
});
