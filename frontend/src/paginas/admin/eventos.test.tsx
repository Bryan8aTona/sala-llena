import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "../../App";
import { alExpirarSesion } from "../../api/cliente";
import { ponerCookieCsrf, retener, servidorFalso } from "../../pruebas/servidor";

// Spec 0006: pantallas de eventos (RN-4, RN-5, RNF-4, RNF-5, RNF-9, RNF-10).
const SESION = {
  "GET /api/admin/sesion/": { status: 200, cuerpo: { usuario: "ana", nombre: "Ana" } },
};
const COBRO = {
  "GET /api/admin/datos-cobro/": {
    status: 404,
    cuerpo: { detail: "Aún no tienes datos de cobro." },
  },
};
const LISTA = "/api/admin/eventos/";

function evento(extra: Record<string, unknown> = {}) {
  return {
    id: 7,
    nombre: "Función privada",
    descripcion: "",
    slug_publico: "abc",
    estado: "borrador",
    modalidad: null,
    inicio: "2026-07-15T02:30:00Z",
    cierre_apartados: null,
    precio_base: "150.00",
    max_por_apartado: 6,
    vigencia_horas: 24,
    prorroga_horas: 48,
    pregunta_nota: "",
    creado_en: "2026-06-01T12:00:00Z",
    apartados_abiertos: false,
    ...extra,
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
  ponerCookieCsrf(null);
  alExpirarSesion(null);
});

function abrir(ruta: string) {
  ponerCookieCsrf("token");
  const consultas = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={consultas}>
      <MemoryRouter initialEntries={[ruta]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const campo = (nombre: string) => screen.getByLabelText(nombre) as HTMLInputElement;
const poner = (nombre: string, valor: string) =>
  fireEvent.change(campo(nombre), { target: { value: valor } });

// --- Lista ---

test("la lista muestra estado en texto y fechas en hora de Ciudad de México", async () => {
  servidorFalso({
    ...SESION,
    ...COBRO,
    [`GET ${LISTA}`]: {
      status: 200,
      cuerpo: [
        evento({ id: 1, nombre: "Uno", estado: "publicado", apartados_abiertos: true }),
        evento({ id: 2, nombre: "Dos", estado: "publicado", apartados_abiertos: false }),
        evento({ id: 3, nombre: "Tres", estado: "pausado", inicio: null }),
        evento({ id: 4, nombre: "Cuatro" }),
      ],
    },
  });
  abrir("/admin");

  const uno = (await screen.findByRole("link", { name: "Uno" })).closest("li") as HTMLElement;
  expect(within(uno).getByText("Publicado")).toBeDefined();
  expect(within(uno).getByText("Apartados abiertos")).toBeDefined();
  expect(within(uno).getByText("14/07/2026, 20:30")).toBeDefined();
  expect(within(uno).getByText("$150.00")).toBeDefined();
  const dos = screen.getByRole("link", { name: "Dos" }).closest("li") as HTMLElement;
  expect(within(dos).getByText("Apartados cerrados")).toBeDefined();
  const tres = screen.getByRole("link", { name: "Tres" }).closest("li") as HTMLElement;
  expect(within(tres).getByText("En pausa")).toBeDefined();
  expect(within(tres).getAllByText("Sin fecha").length).toBe(2);
  const cuatro = screen.getByRole("link", { name: "Cuatro" }).closest("li") as HTMLElement;
  expect(within(cuatro).getByText("Borrador")).toBeDefined();
  expect(within(cuatro).getByText("Al inicio")).toBeDefined();
  expect(screen.getByRole("link", { name: "Uno" }).getAttribute("href")).toBe("/admin/eventos/1");
});

test("sin eventos lo dice y ofrece crear uno", async () => {
  servidorFalso({ ...SESION, ...COBRO, [`GET ${LISTA}`]: { status: 200, cuerpo: [] } });
  abrir("/admin");

  expect(await screen.findByText("Aún no tienes eventos.")).toBeDefined();
  expect(screen.getByRole("link", { name: "Crear evento" }).getAttribute("href")).toBe(
    "/admin/eventos/nuevo",
  );
});

test("si la lista falla muestra el mensaje", async () => {
  servidorFalso({ ...SESION, ...COBRO, [`GET ${LISTA}`]: { status: 500, cuerpo: "boom" } });
  abrir("/admin");

  expect((await screen.findByRole("alert")).textContent).toBe(
    "Algo salió mal de nuestro lado. Inténtalo de nuevo en un momento.",
  );
});

// --- Crear ---

test("crear arranca con los valores por defecto y envía fechas sin zona y vacíos como null", async () => {
  const { peticiones } = servidorFalso({
    ...SESION,
    ...COBRO,
    [`GET ${LISTA}`]: { status: 200, cuerpo: [] },
    [`POST ${LISTA}`]: { status: 201, cuerpo: evento() },
    "GET /api/admin/eventos/7/": { status: 200, cuerpo: evento() },
  });
  abrir("/admin/eventos/nuevo");

  await screen.findByRole("heading", { name: "Crear evento" });
  expect(campo("Máximo de lugares por apartado").value).toBe("6");
  expect(campo("Horas para transferir").value).toBe("24");
  expect(campo("Horas de prórroga").value).toBe("48");
  expect(screen.getByText("Si lo dejas vacío, los apartados cierran al inicio.")).toBeDefined();

  poner("Nombre del evento", "Función privada");
  poner("Precio base (MXN)", "150.00");
  poner("Inicio", "2026-07-14T20:30");
  fireEvent.click(screen.getByRole("button", { name: "Guardar" }));

  expect(await screen.findByRole("heading", { name: "Función privada" })).toBeDefined();
  const envio = peticiones.find((p) => p.metodo === "POST");
  expect(envio?.csrf).toBe("token");
  expect(envio?.cuerpo).toEqual({
    nombre: "Función privada",
    descripcion: "",
    precio_base: "150.00",
    inicio: "2026-07-14T20:30",
    cierre_apartados: null,
    max_por_apartado: 6,
    vigencia_horas: 24,
    prorroga_horas: 48,
    pregunta_nota: "",
  });
});

test("los errores del servidor salen junto a su campo y el foco va al primero", async () => {
  servidorFalso({
    ...SESION,
    ...COBRO,
    [`POST ${LISTA}`]: {
      status: 400,
      cuerpo: {
        nombre: ["Escribe el nombre del evento."],
        precio_base: ["Escribe el precio base."],
        cierre_apartados: ["Primero pon la fecha de inicio."],
      },
    },
  });
  abrir("/admin/eventos/nuevo");
  await screen.findByLabelText("Nombre del evento");

  poner("Horas para transferir", "abc");
  fireEvent.click(screen.getByRole("button", { name: "Guardar" }));

  const mensaje = await screen.findByText("Escribe el nombre del evento.");
  expect(campo("Nombre del evento").getAttribute("aria-describedby")).toContain(mensaje.id);
  expect(campo("Nombre del evento").getAttribute("aria-invalid")).toBe("true");
  expect(screen.getByText("Escribe el precio base.")).toBeDefined();
  expect(screen.getByText("Primero pon la fecha de inicio.")).toBeDefined();
  await waitFor(() => expect(document.activeElement).toBe(campo("Nombre del evento")));
  expect(screen.queryByRole("alert")).toBeNull();
});

test("un entero mal escrito se manda tal cual para que el servidor diga qué corregir", async () => {
  const { peticiones } = servidorFalso({
    ...SESION,
    ...COBRO,
    [`POST ${LISTA}`]: {
      status: 400,
      cuerpo: { vigencia_horas: ["Escribe un número entero de horas, de 1 a 720."] },
    },
  });
  abrir("/admin/eventos/nuevo");
  await screen.findByLabelText("Nombre del evento");

  poner("Horas para transferir", "abc");
  fireEvent.click(screen.getByRole("button", { name: "Guardar" }));

  await screen.findByText("Escribe un número entero de horas, de 1 a 720.");
  const cuerpo = peticiones.find((p) => p.metodo === "POST")?.cuerpo ?? {};
  expect((cuerpo as { vigencia_horas: unknown }).vigencia_horas).toBe("abc");
});

// --- Detalle y edición ---

test("editar precarga las fechas en hora de Ciudad de México y envía el PATCH", async () => {
  const { peticiones } = servidorFalso({
    ...SESION,
    "GET /api/admin/eventos/7/": {
      status: 200,
      cuerpo: evento({ cierre_apartados: "2026-07-15T01:00:00Z" }),
    },
    "PATCH /api/admin/eventos/7/": { status: 200, cuerpo: evento({ nombre: "Nuevo" }) },
    [`GET ${LISTA}`]: { status: 200, cuerpo: [] },
  });
  abrir("/admin/eventos/7");

  await screen.findByRole("heading", { name: "Función privada" });
  expect(campo("Inicio").value).toBe("2026-07-14T20:30");
  expect(campo("Cierre de apartados (opcional)").value).toBe("2026-07-14T19:00");

  poner("Nombre del evento", "Nuevo");
  fireEvent.click(screen.getByRole("button", { name: "Guardar" }));

  expect((await screen.findByRole("status")).textContent).toBe("Guardamos los cambios.");
  const envio = peticiones.find((p) => p.metodo === "PATCH");
  expect(envio?.csrf).toBe("token");
  expect(envio?.cuerpo).toMatchObject({
    nombre: "Nuevo",
    inicio: "2026-07-14T20:30",
    cierre_apartados: "2026-07-14T19:00",
  });
  poner("Nombre del evento", "Otro");
  expect(screen.queryByRole("status")).toBeNull();
});

test("un evento que no existe dice que no se encontró", async () => {
  servidorFalso({
    ...SESION,
    "GET /api/admin/eventos/9/": { status: 404, cuerpo: { detail: "No encontrado." } },
  });
  abrir("/admin/eventos/9");

  expect(await screen.findByRole("heading", { name: "No encontramos esta página" })).toBeDefined();
});

// --- Acciones (RN-4, RN-5) ---

const botones = () =>
  screen
    .getAllByRole("button")
    .map((b) => b.textContent)
    .filter((t) => t !== "Guardar" && t !== "Cerrar sesión");

test.each([
  ["borrador", false, ["Publicar"]],
  ["publicado", true, ["Pausar", "Cerrar apartados"]],
  ["publicado", false, ["Pausar"]],
  ["pausado", false, ["Reanudar", "Cerrar apartados"]],
])(
  "un evento %s (apartados abiertos: %s) ofrece sus acciones",
  async (estado, abiertos, esperados) => {
    servidorFalso({
      ...SESION,
      "GET /api/admin/eventos/7/": {
        status: 200,
        cuerpo: evento({ estado, apartados_abiertos: abiertos }),
      },
    });
    abrir("/admin/eventos/7");

    await screen.findByRole("heading", { name: "Función privada" });
    expect(botones()).toEqual(esperados);
  },
);

test("publicar manda el POST con CSRF y avisa", async () => {
  const { peticiones } = servidorFalso({
    ...SESION,
    "GET /api/admin/eventos/7/": { status: 200, cuerpo: evento() },
    "POST /api/admin/eventos/7/publicar/": {
      status: 200,
      cuerpo: evento({ estado: "publicado", apartados_abiertos: true }),
    },
    [`GET ${LISTA}`]: { status: 200, cuerpo: [] },
  });
  abrir("/admin/eventos/7");
  fireEvent.click(await screen.findByRole("button", { name: "Publicar" }));

  expect((await screen.findByRole("status")).textContent).toBe("Publicaste el evento.");
  expect(peticiones.find((p) => p.metodo === "POST")?.csrf).toBe("token");
  expect(screen.getByText("Apartados abiertos")).toBeDefined();
  expect(botones()).toEqual(["Pausar", "Cerrar apartados"]);
});

test("publicar rechazado dice qué falta y enlaza cada requisito", async () => {
  servidorFalso({
    ...SESION,
    "GET /api/admin/eventos/7/": { status: 200, cuerpo: evento({ inicio: null }) },
    "POST /api/admin/eventos/7/publicar/": {
      status: 400,
      cuerpo: {
        inicio: ["Pon la fecha de inicio."],
        lugares: ["Configura los lugares del evento."],
        datos_cobro: ["Agrega tus datos de cobro."],
      },
    },
  });
  abrir("/admin/eventos/7");
  fireEvent.click(await screen.findByRole("button", { name: "Publicar" }));

  const alerta = await screen.findByRole("alert");
  expect(within(alerta).getByText("Para publicar te falta:")).toBeDefined();
  expect(
    within(alerta)
      .getByRole("link", { name: "Configura los lugares del evento." })
      .getAttribute("href"),
  ).toBe("/admin/eventos/7/lugares");
  expect(screen.getByRole("link", { name: "Configurar lugares" }).getAttribute("href")).toBe(
    "/admin/eventos/7/lugares",
  );
  expect(
    within(alerta).getByRole("link", { name: "Agrega tus datos de cobro." }).getAttribute("href"),
  ).toBe("/admin/datos-cobro");
  fireEvent.click(within(alerta).getByRole("button", { name: "Pon la fecha de inicio." }));
  expect(document.activeElement).toBe(campo("Inicio"));
});

test("un 409 se muestra con el texto del servidor", async () => {
  servidorFalso({
    ...SESION,
    "GET /api/admin/eventos/7/": { status: 200, cuerpo: evento({ estado: "pausado" }) },
    "POST /api/admin/eventos/7/cerrar/": {
      status: 409,
      cuerpo: { detail: "Publica el evento primero." },
    },
  });
  abrir("/admin/eventos/7");
  fireEvent.click(await screen.findByRole("button", { name: "Cerrar apartados" }));

  expect((await screen.findByRole("alert")).textContent).toBe("Publica el evento primero.");
});

test("cerrar apartados avisa; si el cierre no cambió, dice que ya estaban cerrados", async () => {
  const cierre = "2026-07-10T00:00:00Z";
  servidorFalso({
    ...SESION,
    "GET /api/admin/eventos/7/": {
      status: 200,
      cuerpo: evento({ estado: "pausado", cierre_apartados: cierre }),
    },
    "POST /api/admin/eventos/7/cerrar/": () => {
      return {
        status: 200,
        cuerpo: evento({
          estado: "pausado",
          cierre_apartados: "2026-07-12T00:00:00Z",
        }),
      };
    },
    [`GET ${LISTA}`]: { status: 200, cuerpo: [] },
  });
  abrir("/admin/eventos/7");
  fireEvent.click(await screen.findByRole("button", { name: "Cerrar apartados" }));
  expect((await screen.findByRole("status")).textContent).toBe("Cerraste los apartados.");

  fireEvent.click(screen.getByRole("button", { name: "Cerrar apartados" }));
  await waitFor(() =>
    expect(screen.getByRole("status").textContent).toBe("Los apartados ya estaban cerrados."),
  );
});

test("un id que no es número no hace petición y dice que no se encontró", async () => {
  const { peticiones } = servidorFalso({ ...SESION });
  abrir("/admin/eventos/abc");

  expect(await screen.findByRole("heading", { name: "No encontramos esta página" })).toBeDefined();
  expect(peticiones.some((p) => p.ruta.includes("/eventos/"))).toBe(false);
});

test("al editar el formulario se quitan la lista de faltantes y el aviso anteriores", async () => {
  servidorFalso({
    ...SESION,
    "GET /api/admin/eventos/7/": { status: 200, cuerpo: evento({ inicio: null }) },
    "POST /api/admin/eventos/7/publicar/": {
      status: 400,
      cuerpo: { inicio: ["Pon la fecha de inicio."] },
    },
  });
  abrir("/admin/eventos/7");
  fireEvent.click(await screen.findByRole("button", { name: "Publicar" }));
  await screen.findByText("Para publicar te falta:");

  poner("Inicio", "2026-07-14T20:30");

  expect(screen.queryByText("Para publicar te falta:")).toBeNull();
});

// --- Mientras se guarda (RN-4, RN-5, issue #64) ---

const CAMPOS_EVENTO = [
  "Nombre del evento",
  "Descripción (opcional)",
  "Precio base (MXN)",
  "Inicio",
  "Cierre de apartados (opcional)",
  "Máximo de lugares por apartado",
  "Horas para transferir",
  "Horas de prórroga",
  "Pregunta para quien aparta (opcional)",
];
const editables = () => CAMPOS_EVENTO.filter((nombre) => !campo(nombre).matches(":disabled"));

test("al editar, los campos se bloquean mientras envía y se liberan con el aviso", async () => {
  servidorFalso({
    ...SESION,
    "GET /api/admin/eventos/7/": { status: 200, cuerpo: evento() },
    "PATCH /api/admin/eventos/7/": { status: 200, cuerpo: evento({ nombre: "Nuevo" }) },
    [`GET ${LISTA}`]: { status: 200, cuerpo: [] },
  });
  abrir("/admin/eventos/7");
  await screen.findByRole("heading", { name: "Función privada" });
  const soltar = retener("PATCH");

  poner("Nombre del evento", "Nuevo");
  fireEvent.click(screen.getByRole("button", { name: "Guardar" }));

  await screen.findByRole("button", { name: "Guardando…" });
  expect(editables()).toEqual([]);
  soltar();
  expect((await screen.findByRole("status")).textContent).toBe("Guardamos los cambios.");
  expect(editables()).toEqual(CAMPOS_EVENTO);
});

test("al crear, los campos se bloquean mientras envía", async () => {
  servidorFalso({
    ...SESION,
    ...COBRO,
    [`POST ${LISTA}`]: { status: 201, cuerpo: evento() },
    "GET /api/admin/eventos/7/": { status: 200, cuerpo: evento() },
  });
  abrir("/admin/eventos/nuevo");
  await screen.findByRole("heading", { name: "Crear evento" });
  const soltar = retener("POST");

  fireEvent.click(screen.getByRole("button", { name: "Guardar" }));

  await screen.findByRole("button", { name: "Guardando…" });
  expect(editables()).toEqual([]);
  soltar();
  expect(await screen.findByRole("heading", { name: "Función privada" })).toBeDefined();
});

test("tras un 400 los campos se liberan, con lo escrito y el foco en el campo marcado", async () => {
  servidorFalso({
    ...SESION,
    "GET /api/admin/eventos/7/": { status: 200, cuerpo: evento() },
    "PATCH /api/admin/eventos/7/": {
      status: 400,
      cuerpo: { precio_base: ["Escribe el precio base."] },
    },
  });
  abrir("/admin/eventos/7");
  await screen.findByRole("heading", { name: "Función privada" });
  const soltar = retener("PATCH");
  poner("Nombre del evento", "Otro");

  fireEvent.click(screen.getByRole("button", { name: "Guardar" }));

  await screen.findByRole("button", { name: "Guardando…" });
  expect(editables()).toEqual([]);
  soltar();
  await screen.findByText("Escribe el precio base.");
  expect(editables()).toEqual(CAMPOS_EVENTO);
  expect(campo("Nombre del evento").value).toBe("Otro");
  await waitFor(() => expect(document.activeElement).toBe(campo("Precio base (MXN)")));
});
