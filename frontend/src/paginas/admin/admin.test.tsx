import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "../../App";
import { ponerCookieCsrf, servidorFalso } from "../../pruebas/servidor";

const ANA = { usuario: "ana", nombre: "Ana" };
const SIN_SESION = { status: 401, cuerpo: { detail: "Inicia sesión para continuar." } };

afterEach(() => {
  vi.unstubAllGlobals();
  ponerCookieCsrf(null);
});

function abrir(ruta: string) {
  ponerCookieCsrf("token");
  const cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={cliente}>
      <MemoryRouter initialEntries={[ruta]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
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
