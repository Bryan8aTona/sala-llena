import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "../../App";
import { alExpirarSesion, cliente } from "../../api/cliente";
import { claveDatosCobro } from "../../api/cobro";
import { conectarExpiracion } from "../../api/sesion";
import { ponerCookieCsrf, servidorFalso } from "../../pruebas/servidor";

const ANA = { usuario: "ana", nombre: "Ana" };
const SIN_SESION = { status: 401, cuerpo: { detail: "Inicia sesión para continuar." } };

afterEach(() => {
  vi.unstubAllGlobals();
  ponerCookieCsrf(null);
  alExpirarSesion(null);
});

function abrir(ruta: string | { pathname: string; state: unknown }) {
  ponerCookieCsrf("token");
  const consultas = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={consultas}>
      <MemoryRouter initialEntries={[ruta]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return consultas;
}

const campos = () => ({
  usuario: screen.getByLabelText("Usuario"),
  contrasena: screen.getByLabelText("Contraseña"),
  enviar: screen.getByRole("button", { name: "Entrar" }),
});

// Criterio 1: sin sesión, cualquier ruta de administración lleva al inicio de sesión.
test.each(["/admin", "/admin/eventos/3", "/admin/loquesea"])(
  "sin sesión, %s lleva a entrar",
  async (ruta) => {
    servidorFalso({ "GET /api/admin/sesion/": SIN_SESION });
    abrir(ruta);
    expect(await screen.findByRole("heading", { name: "Entrar" })).toBeDefined();
  },
);

test("con sesión, /admin muestra el marco con el nombre de la cuenta", async () => {
  servidorFalso({ "GET /api/admin/sesion/": { status: 200, cuerpo: ANA } });
  abrir("/admin");
  expect(await screen.findByText("Ana")).toBeDefined();
  expect(screen.getByRole("button", { name: "Cerrar sesión" })).toBeDefined();
});

test("con sesión, entrar redirige al marco", async () => {
  servidorFalso({ "GET /api/admin/sesion/": { status: 200, cuerpo: ANA } });
  abrir("/admin/entrar");
  expect(await screen.findByRole("button", { name: "Cerrar sesión" })).toBeDefined();
});

// Criterio 2: iniciar y cerrar sesión funcionan.
test("iniciar sesión manda las credenciales con CSRF y abre el marco", async () => {
  const { peticiones } = servidorFalso({
    "GET /api/admin/sesion/": SIN_SESION,
    "POST /api/admin/sesion/": { status: 200, cuerpo: ANA },
  });
  abrir("/admin");
  await screen.findByRole("heading", { name: "Entrar" });
  fireEvent.change(campos().usuario, { target: { value: "ana" } });
  fireEvent.change(campos().contrasena, { target: { value: "secreta" } });
  fireEvent.click(campos().enviar);
  expect(await screen.findByRole("button", { name: "Cerrar sesión" })).toBeDefined();
  const envio = peticiones.find((p) => p.metodo === "POST");
  expect(envio?.cuerpo).toEqual({ usuario: "ana", contrasena: "secreta" });
  expect(envio?.csrf).toBe("token");
});

test("tras entrar vuelve a la ruta que se pidió", async () => {
  servidorFalso({
    "GET /api/admin/sesion/": SIN_SESION,
    "POST /api/admin/sesion/": { status: 200, cuerpo: ANA },
  });
  abrir("/admin/eventos/3");
  await screen.findByRole("heading", { name: "Entrar" });
  fireEvent.change(campos().usuario, { target: { value: "ana" } });
  fireEvent.change(campos().contrasena, { target: { value: "x" } });
  fireEvent.click(campos().enviar);
  // Esa ruta aún no existe: el marco la muestra como «no encontrada», no el inicio de sesión.
  expect(await screen.findByRole("heading", { name: "No encontramos esta página" })).toBeDefined();
});

test("cerrar sesión llama a DELETE con CSRF y regresa a entrar", async () => {
  const { peticiones } = servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: ANA },
    "DELETE /api/admin/sesion/": { status: 204 },
  });
  abrir("/admin");
  fireEvent.click(await screen.findByRole("button", { name: "Cerrar sesión" }));
  expect(await screen.findByRole("heading", { name: "Entrar" })).toBeDefined();
  expect(peticiones.find((p) => p.metodo === "DELETE")?.csrf).toBe("token");
});

// Criterio 2 (errores en español, RNF-10).
test.each([
  [400, { detail: "Usuario o contraseña incorrectos." }, "Usuario o contraseña incorrectos."],
  [
    429,
    { detail: "Demasiados intentos. Inténtalo de nuevo en 1 minuto." },
    "Demasiados intentos. Inténtalo de nuevo en 1 minuto.",
  ],
  [
    403,
    { detail: "No pudimos verificar tu petición. Recarga la página e inténtalo de nuevo." },
    "No pudimos verificar tu petición. Recarga la página e inténtalo de nuevo.",
  ],
  [400, { usuario: ["This field is required."] }, "Escribe tu usuario."],
  [500, "boom", "Algo salió mal de nuestro lado. Inténtalo de nuevo en un momento."],
])("error %i del servidor se muestra en español", async (status, cuerpo, mensaje) => {
  servidorFalso({
    "GET /api/admin/sesion/": SIN_SESION,
    "POST /api/admin/sesion/": { status, cuerpo },
  });
  abrir("/admin/entrar");
  await screen.findByRole("heading", { name: "Entrar" });
  fireEvent.change(campos().usuario, { target: { value: "ana" } });
  fireEvent.change(campos().contrasena, { target: { value: "mala" } });
  fireEvent.click(campos().enviar);
  const alerta = await screen.findByRole("alert");
  expect(alerta.textContent).toBe(mensaje);
});

test("un fallo de red se muestra en español", async () => {
  servidorFalso({ "GET /api/admin/sesion/": SIN_SESION });
  abrir("/admin/entrar");
  await screen.findByRole("heading", { name: "Entrar" });
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  fireEvent.change(campos().usuario, { target: { value: "ana" } });
  fireEvent.change(campos().contrasena, { target: { value: "x" } });
  fireEvent.click(campos().enviar);
  const alerta = await screen.findByRole("alert");
  expect(alerta.textContent).toBe("No pudimos conectar. Revisa tu conexión e inténtalo de nuevo.");
});

test("el formulario tiene los atributos para el teclado del teléfono", async () => {
  servidorFalso({ "GET /api/admin/sesion/": SIN_SESION });
  abrir("/admin/entrar");
  await screen.findByRole("heading", { name: "Entrar" });
  const { usuario, contrasena } = campos();
  expect(usuario.getAttribute("autocapitalize")).toBe("none");
  expect(usuario.getAttribute("autocomplete")).toBe("username");
  expect(contrasena.getAttribute("type")).toBe("password");
  expect(contrasena.getAttribute("autocomplete")).toBe("current-password");
});

test("un fallo al consultar la sesión ofrece reintentar, no manda a entrar", async () => {
  servidorFalso({ "GET /api/admin/sesion/": { status: 500, cuerpo: "boom" } });
  abrir("/admin");
  expect(await screen.findByRole("button", { name: "Reintentar" })).toBeDefined();
  await waitFor(() => expect(screen.queryByRole("heading", { name: "Entrar" })).toBeNull());
});

test("cerrar sesión con 403 muestra el error en español y conserva la sesión", async () => {
  servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: ANA },
    "GET /api/admin/eventos/": { status: 200, cuerpo: [] },
    "DELETE /api/admin/sesion/": {
      status: 403,
      cuerpo: {
        detail: "No pudimos verificar tu petición. Recarga la página e inténtalo de nuevo.",
      },
    },
  });
  abrir("/admin");
  fireEvent.click(await screen.findByRole("button", { name: "Cerrar sesión" }));
  const alerta = await screen.findByRole("alert");
  expect(alerta.textContent).toBe(
    "No pudimos verificar tu petición. Recarga la página e inténtalo de nuevo.",
  );
  expect(screen.getByRole("button", { name: "Cerrar sesión" })).toBeDefined();
});

test("cerrar sesión con un fallo de red muestra el mensaje de conexión", async () => {
  servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: ANA },
    "GET /api/admin/eventos/": { status: 200, cuerpo: [] },
  });
  abrir("/admin");
  const boton = await screen.findByRole("button", { name: "Cerrar sesión" });
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  fireEvent.click(boton);
  expect((await screen.findByRole("alert")).textContent).toBe(
    "No pudimos conectar. Revisa tu conexión e inténtalo de nuevo.",
  );
});

test("cerrar sesión con 401 (la sesión ya no existía) también regresa a entrar", async () => {
  servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: ANA },
    "DELETE /api/admin/sesion/": SIN_SESION,
  });
  abrir("/admin");
  fireEvent.click(await screen.findByRole("button", { name: "Cerrar sesión" }));
  expect(await screen.findByRole("heading", { name: "Entrar" })).toBeDefined();
});

// Sin redirecciones abiertas: solo se vuelve a rutas internas de administración.
test.each([
  "https://otro.sitio/",
  "//otro.sitio",
  "/admin/entrar",
  "/adminx",
  "/cualquier-cosa",
  42,
])("con sesión, el destino %s no se respeta y cae en /admin", async (desde) => {
  servidorFalso({ "GET /api/admin/sesion/": { status: 200, cuerpo: ANA } });
  abrir({ pathname: "/admin/entrar", state: { desde } });
  expect(await screen.findByRole("heading", { name: "Tus eventos" })).toBeDefined();
});

// Con `staleTime` infinito, este 401 es la única vía para que una sesión caducada lleve a entrar.
test("un 401 en otra ruta de administración expira la sesión y lleva a entrar", async () => {
  servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: ANA },
    "GET /api/admin/eventos/": SIN_SESION,
  });
  const consultas = abrir("/admin");
  await screen.findByRole("heading", { name: "Tus eventos" });
  conectarExpiracion(consultas);
  // Todavía no hay otras rutas en el contrato; el cast se quita cuando #14 las agregue.
  await cliente.GET("/api/admin/eventos/" as never);
  expect(await screen.findByRole("heading", { name: "Entrar" })).toBeDefined();
});

// RNF-5: toda la interfaz con zonas táctiles de 44 px, incluidos los enlaces sueltos.
test("la página no encontrada tiene <main> y un enlace con zona táctil", async () => {
  servidorFalso({ "GET /api/admin/sesion/": SIN_SESION });
  abrir("/ruta-que-no-existe");
  const enlace = await screen.findByRole("link", { name: "Volver al inicio" });
  expect(screen.getByRole("main")).toBeDefined();
  expect(enlace.classList.contains("enlace-tactil")).toBe(true);
});

// Spec 0004: datos de cobro (RN-3). El marco los enlaza y el inicio avisa mientras no existan.
const RUTA_COBRO = "GET /api/admin/datos-cobro/";
const SIN_DATOS = { status: 404, cuerpo: { detail: "Aún no tienes datos de cobro." } };
const AVISO_SIN_COBRO = "Sin datos de cobro no puedes publicar eventos.";
const DATOS = {
  banco: "BBVA",
  titular: "Ana López",
  cuenta_o_clabe: "032180000118359719",
  instrucciones: "",
};
const DATOS_200 = { status: 200, cuerpo: DATOS };

test("el marco tiene el enlace «Datos de cobro» que lleva a la pantalla", async () => {
  servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: ANA },
    [RUTA_COBRO]: DATOS_200,
  });
  abrir("/admin");

  fireEvent.click(await screen.findByRole("link", { name: "Datos de cobro" }));

  expect(await screen.findByRole("heading", { name: "Datos de cobro" })).toBeDefined();
  expect(await screen.findByLabelText("Banco")).toBeDefined();
});

test("sin datos de cobro, el inicio avisa y su enlace lleva al formulario vacío", async () => {
  servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: ANA },
    [RUTA_COBRO]: SIN_DATOS,
  });
  abrir("/admin");

  expect(await screen.findByText(AVISO_SIN_COBRO, { exact: false })).toBeDefined();
  fireEvent.click(screen.getByRole("link", { name: "Agregar datos de cobro" }));

  expect(await screen.findByRole("heading", { name: "Datos de cobro" })).toBeDefined();
  expect(((await screen.findByLabelText("Banco")) as HTMLInputElement).value).toBe("");
});

test("con datos de cobro, el inicio no muestra el aviso", async () => {
  servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: ANA },
    [RUTA_COBRO]: DATOS_200,
  });
  const consultas = abrir("/admin");
  await screen.findByRole("heading", { name: "Tus eventos" });

  await waitFor(() => expect(consultas.getQueryData(claveDatosCobro)).toEqual(DATOS));
  await act(async () => {});

  expect(screen.queryByText(AVISO_SIN_COBRO, { exact: false })).toBeNull();
});

test("mientras carga o si falla la consulta, el inicio no avisa", async () => {
  servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: ANA },
    [RUTA_COBRO]: { status: 500, cuerpo: "boom" },
  });
  const consultas = abrir("/admin");
  await screen.findByRole("heading", { name: "Tus eventos" });
  expect(screen.queryByText(AVISO_SIN_COBRO, { exact: false })).toBeNull();

  await waitFor(() => expect(consultas.getQueryState(claveDatosCobro)?.status).toBe("error"));
  await act(async () => {});

  expect(screen.queryByText(AVISO_SIN_COBRO, { exact: false })).toBeNull();
});
