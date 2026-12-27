import { onlineManager, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, useLocation, useNavigate } from "react-router";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "../../App";
import { alExpirarSesion } from "../../api/cliente";
import { conectarExpiracion } from "../../api/sesion";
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
  onlineManager.setOnline(true);
});

/** El botón «Atrás» del navegador y el estado de la ruta actual. */
let irAtras = () => {};
let estadoDeRuta: unknown = null;
function Historial() {
  const navegar = useNavigate();
  estadoDeRuta = useLocation().state;
  irAtras = () => navegar(-1);
  return null;
}

function abrir(ruta: string) {
  ponerCookieCsrf("token");
  const consultas = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={consultas}>
      <MemoryRouter initialEntries={[ruta]}>
        <App />
        <Historial />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return consultas;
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
  expect(envio?.cuerpo).toMatchObject({ nombre: "Nuevo", inicio: "2026-07-14T20:30" });
  // RN-5: el cierre que nadie tocó no se manda.
  expect(envio?.cuerpo).not.toHaveProperty("cierre_apartados");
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

// --- El cierre nuevo en la misma visita (RN-5, issue #67) ---

const EVENTO = "/api/admin/eventos/7/";
const CERRAR = `${EVENTO}cerrar/`;
const CIERRE = "Cierre de apartados (opcional)";
const CERRADO = "2026-07-10T18:30:00Z";
const CERRADO_LOCAL = "2026-07-10T12:30";
const publicado = (extra: Record<string, unknown> = {}) =>
  evento({ estado: "publicado", apartados_abiertos: true, ...extra });
const cerrado = (extra: Record<string, unknown> = {}) =>
  evento({ estado: "publicado", cierre_apartados: CERRADO, ...extra });
const tocar = (nombre: string) => fireEvent.click(screen.getByRole("button", { name: nombre }));
const enviados = (peticiones: { metodo: string; cuerpo: unknown }[], metodo: string) =>
  peticiones.filter((p) => p.metodo === metodo).map((p) => p.cuerpo);

async function enElEvento() {
  await screen.findByRole("heading", { name: "Función privada" });
}

test("RN-5: tras cerrar apartados, el formulario toma el cierre y guardar no lo reabre", async () => {
  const { peticiones } = servidorFalso({
    ...SESION,
    [`GET ${EVENTO}`]: { status: 200, cuerpo: publicado() },
    [`POST ${CERRAR}`]: { status: 200, cuerpo: cerrado() },
    [`PATCH ${EVENTO}`]: { status: 200, cuerpo: cerrado({ nombre: "Nuevo" }) },
  });
  abrir("/admin/eventos/7");
  await enElEvento();
  poner("Descripción (opcional)", "Sin guardar");

  tocar("Cerrar apartados");

  await screen.findByText("Cerraste los apartados.");
  expect(campo(CIERRE).value).toBe(CERRADO_LOCAL);
  expect(campo("Descripción (opcional)").value).toBe("Sin guardar");

  poner("Nombre del evento", "Nuevo");
  tocar("Guardar");
  await screen.findByText("Guardamos los cambios.");
  const envio = enviados(peticiones, "PATCH")[0];
  expect(envio).toMatchObject({ nombre: "Nuevo", descripcion: "Sin guardar" });
  expect(envio).not.toHaveProperty("cierre_apartados");
});

test("RN-5: si cerrar se queda sin respuesta pero el servidor cerró, toma el cierre", async () => {
  let enServidor = publicado();
  servidorFalso({
    ...SESION,
    [`GET ${EVENTO}`]: () => ({ status: 200, cuerpo: enServidor }),
    [`POST ${CERRAR}`]: () => {
      enServidor = cerrado();
      return { status: 502, cuerpo: "sin respuesta" };
    },
  });
  abrir("/admin/eventos/7");
  await enElEvento();

  tocar("Cerrar apartados");

  await screen.findByRole("alert");
  await waitFor(() => expect(campo(CIERRE).value).toBe(CERRADO_LOCAL));
});

test("RN-5: si el cierre no se movió, se queda lo escrito", async () => {
  servidorFalso({
    ...SESION,
    [`GET ${EVENTO}`]: { status: 200, cuerpo: cerrado({ estado: "pausado" }) },
    [`POST ${CERRAR}`]: { status: 200, cuerpo: cerrado({ estado: "pausado" }) },
  });
  abrir("/admin/eventos/7");
  await enElEvento();
  poner(CIERRE, "2026-07-11T10:00");

  tocar("Cerrar apartados");

  await screen.findByText("Los apartados ya estaban cerrados.");
  expect(campo(CIERRE).value).toBe("2026-07-11T10:00");
});

test("RN-5: mientras corre una acción no se puede guardar el formulario", async () => {
  servidorFalso({
    ...SESION,
    [`GET ${EVENTO}`]: { status: 200, cuerpo: publicado() },
    [`POST ${CERRAR}`]: { status: 200, cuerpo: cerrado() },
  });
  abrir("/admin/eventos/7");
  await enElEvento();
  const soltar = retener("POST", CERRAR);

  tocar("Cerrar apartados");

  await waitFor(() => expect(editables()).toEqual([]));
  expect(screen.getByRole("button", { name: "Guardar" }).matches(":disabled")).toBe(true);
  soltar();
  await screen.findByText("Cerraste los apartados.");
  expect(editables()).toEqual(CAMPOS_EVENTO);
});

test("RN-5: mientras se guarda el formulario no salen acciones activas", async () => {
  servidorFalso({
    ...SESION,
    [`GET ${EVENTO}`]: { status: 200, cuerpo: publicado() },
    [`PATCH ${EVENTO}`]: { status: 200, cuerpo: publicado() },
  });
  abrir("/admin/eventos/7");
  await enElEvento();
  const soltar = retener("PATCH");

  tocar("Guardar");

  await screen.findByRole("button", { name: "Guardando…" });
  for (const nombre of ["Pausar", "Cerrar apartados"]) {
    expect(screen.getByRole("button", { name: nombre }).matches(":disabled")).toBe(true);
  }
  soltar();
  await screen.findByText("Guardamos los cambios.");
  expect(screen.getByRole("button", { name: "Pausar" }).matches(":disabled")).toBe(false);
});

// --- Salir y volver con un guardado en curso (RN-4, RN-5, issue #67) ---

const SIN_CONFIRMAR =
  "No pudimos confirmar tus últimos cambios. Revisa los datos antes de guardar.";
const CREAR_SIN_CONFIRMAR =
  "No pudimos confirmar si tu evento se guardó. Revisa tus eventos antes de crearlo otra vez.";
const UNO = { ...COBRO, [`GET ${LISTA}`]: { status: 200, cuerpo: [evento()] } };
const irAlInicio = () => fireEvent.click(screen.getByRole("link", { name: "Sala llena" }));

async function volverAlEvento() {
  fireEvent.click(await screen.findByRole("link", { name: "Función privada" }));
}

async function guardarNombreSinEsperar() {
  poner("Nombre del evento", "Nuevo");
  tocar("Guardar");
  await screen.findByRole("button", { name: "Guardando…" });
}

const terminado = (consultas: QueryClient) => waitFor(() => expect(consultas.isMutating()).toBe(0));

test("al volver con una edición en curso no deja editar y al terminar muestra lo guardado", async () => {
  servidorFalso({
    ...SESION,
    ...UNO,
    [`GET ${EVENTO}`]: { status: 200, cuerpo: publicado() },
    [`PATCH ${EVENTO}`]: { status: 200, cuerpo: publicado({ nombre: "Nuevo" }) },
  });
  abrir("/admin/eventos/7");
  await enElEvento();
  const soltar = retener("PATCH");
  await guardarNombreSinEsperar();

  irAlInicio();
  await volverAlEvento();

  expect((await screen.findByRole("status")).textContent).toBe("Guardando los cambios del evento…");
  expect(screen.queryByLabelText("Nombre del evento")).toBeNull();
  expect(screen.queryByRole("button", { name: "Pausar" })).toBeNull();

  soltar();
  await screen.findByRole("heading", { name: "Nuevo" });
  expect(campo("Nombre del evento").value).toBe("Nuevo");
  expect(screen.queryByRole("status")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
});

test("al volver con «Cerrar apartados» en curso espera y muestra el cierre nuevo", async () => {
  servidorFalso({
    ...SESION,
    ...UNO,
    [`GET ${EVENTO}`]: { status: 200, cuerpo: publicado() },
    [`POST ${CERRAR}`]: { status: 200, cuerpo: cerrado() },
  });
  abrir("/admin/eventos/7");
  await enElEvento();
  const soltar = retener("POST", CERRAR);
  tocar("Cerrar apartados");

  irAlInicio();
  await volverAlEvento();

  await screen.findByText("Guardando los cambios del evento…");
  expect(screen.queryByLabelText(CIERRE)).toBeNull();
  soltar();
  await screen.findByLabelText(CIERRE);
  expect(campo(CIERRE).value).toBe(CERRADO_LOCAL);
});

test("una lectura vieja que llega después de guardar el evento no lo pisa", async () => {
  let enServidor = evento();
  const { peticiones } = servidorFalso({
    ...SESION,
    ...UNO,
    [`GET ${EVENTO}`]: () => ({ status: 200, cuerpo: enServidor }),
    [`PATCH ${EVENTO}`]: { status: 200, cuerpo: evento({ nombre: "Nuevo" }) },
  });
  abrir("/admin/eventos/7");
  await enElEvento();
  const soltarPatch = retener("PATCH");
  const soltarGet = retener("GET", EVENTO);
  await guardarNombreSinEsperar();
  irAlInicio();
  await volverAlEvento();
  const lecturas = () => peticiones.filter((p) => p.metodo === "GET" && p.ruta === EVENTO);
  await waitFor(() => expect(lecturas()).toHaveLength(2));

  soltarPatch();
  await screen.findByRole("heading", { name: "Nuevo" });
  enServidor = evento({ nombre: "Nuevo" });
  await act(async () => {
    soltarGet();
    await new Promise((resolver) => setTimeout(resolver, 0));
  });
  irAlInicio();
  await volverAlEvento();

  await screen.findByRole("heading", { name: "Nuevo" });
  expect(campo("Nombre del evento").value).toBe("Nuevo");
});

test("si la edición que seguía en curso falla, lo dice hasta que se guarda de nuevo", async () => {
  let intento = 0;
  servidorFalso({
    ...SESION,
    ...UNO,
    [`GET ${EVENTO}`]: { status: 200, cuerpo: evento() },
    [`PATCH ${EVENTO}`]: () => {
      intento += 1;
      return intento === 1
        ? { status: 500, cuerpo: "boom" }
        : { status: 200, cuerpo: evento({ nombre: "Nuevo" }) };
    },
  });
  abrir("/admin/eventos/7");
  await enElEvento();
  const soltar = retener("PATCH");
  await guardarNombreSinEsperar();
  irAlInicio();
  await volverAlEvento();
  await screen.findByText("Guardando los cambios del evento…");

  soltar();

  expect((await screen.findByRole("alert")).textContent).toBe(SIN_CONFIRMAR);
  poner("Nombre del evento", "Nuevo");
  tocar("Guardar");
  await screen.findByText("Guardamos los cambios.");
  expect(screen.queryByRole("alert")).toBeNull();
});

test("si la edición falla antes de volver, avisa al volver una sola vez", async () => {
  servidorFalso({
    ...SESION,
    ...UNO,
    [`GET ${EVENTO}`]: { status: 200, cuerpo: evento() },
    [`PATCH ${EVENTO}`]: { status: 400, cuerpo: { nombre: ["Escribe otro nombre."] } },
  });
  const consultas = abrir("/admin/eventos/7");
  await enElEvento();
  const soltar = retener("PATCH");
  await guardarNombreSinEsperar();
  irAlInicio();
  soltar();
  await terminado(consultas);

  await volverAlEvento();
  expect((await screen.findByRole("alert")).textContent).toBe(SIN_CONFIRMAR);

  irAlInicio();
  await volverAlEvento();
  await enElEvento();
  expect(screen.queryByRole("alert")).toBeNull();
});

test("un error que ya se vio en pantalla no se vuelve a avisar al regresar", async () => {
  servidorFalso({
    ...SESION,
    ...UNO,
    [`GET ${EVENTO}`]: { status: 200, cuerpo: evento() },
    [`PATCH ${EVENTO}`]: { status: 500, cuerpo: "boom" },
  });
  abrir("/admin/eventos/7");
  await enElEvento();
  poner("Nombre del evento", "Nuevo");
  tocar("Guardar");
  await screen.findByRole("alert");

  irAlInicio();
  await volverAlEvento();

  await enElEvento();
  expect(screen.queryByRole("alert")).toBeNull();
});

test("si la edición falla sin respuesta clara, al volver muestra lo que sí se guardó", async () => {
  let enServidor = evento();
  const { peticiones } = servidorFalso({
    ...SESION,
    ...UNO,
    [`GET ${EVENTO}`]: () => ({ status: 200, cuerpo: enServidor }),
    [`PATCH ${EVENTO}`]: { status: 502, cuerpo: "sin respuesta" },
  });
  abrir("/admin/eventos/7");
  await enElEvento();
  const soltar = retener("PATCH");
  await guardarNombreSinEsperar();
  irAlInicio();
  await volverAlEvento();
  const lecturas = () => peticiones.filter((p) => p.metodo === "GET" && p.ruta === EVENTO);
  await waitFor(() => expect(lecturas()).toHaveLength(2));

  enServidor = evento({ nombre: "Nuevo" });
  soltar();

  await screen.findByRole("alert");
  expect(campo("Nombre del evento").value).toBe("Nuevo");
});

test("al volver a «Crear evento» a medio guardado espera y lleva al evento creado", async () => {
  const { peticiones } = servidorFalso({
    ...SESION,
    ...UNO,
    [`POST ${LISTA}`]: { status: 201, cuerpo: evento() },
    [`GET ${EVENTO}`]: { status: 200, cuerpo: evento() },
  });
  abrir("/admin/eventos/nuevo");
  await screen.findByRole("heading", { name: "Crear evento" });
  const soltar = retener("POST");
  tocar("Guardar");
  await screen.findByRole("button", { name: "Guardando…" });

  irAlInicio();
  fireEvent.click(await screen.findByRole("link", { name: "Crear evento" }));

  expect((await screen.findByRole("status")).textContent).toBe("Guardando tu evento…");
  expect(screen.queryByLabelText("Nombre del evento")).toBeNull();

  soltar();
  await enElEvento();
  expect(enviados(peticiones, "POST")).toHaveLength(1);
});

test.each([
  ["con la persona de vuelta", true],
  ["antes de que vuelva", false],
])("si crear falla %s, dice que revise sus eventos", async (_caso, vuelveAntes) => {
  servidorFalso({ ...SESION, ...UNO, [`POST ${LISTA}`]: { status: 500, cuerpo: "boom" } });
  const consultas = abrir("/admin/eventos/nuevo");
  await screen.findByRole("heading", { name: "Crear evento" });
  const soltar = retener("POST");
  tocar("Guardar");
  await screen.findByRole("button", { name: "Guardando…" });
  irAlInicio();
  const volver = async () =>
    fireEvent.click(await screen.findByRole("link", { name: "Crear evento" }));

  if (vuelveAntes) {
    await volver();
    await screen.findByText("Guardando tu evento…");
    soltar();
  } else {
    soltar();
    await terminado(consultas);
    await volver();
  }

  expect((await screen.findByRole("alert")).textContent).toBe(CREAR_SIN_CONFIRMAR);
  expect(campo("Nombre del evento").value).toBe("");
});

// RNF-2: la respuesta de un guardado de otra cuenta no entra a la caché de la actual.
const BETO = {
  "DELETE /api/admin/sesion/": { status: 204 },
  "POST /api/admin/sesion/": { status: 200, cuerpo: { usuario: "beto", nombre: "Beto" } },
};

async function entrarComoBeto() {
  tocar("Cerrar sesión");
  fireEvent.change(await screen.findByLabelText("Usuario"), { target: { value: "beto" } });
  poner("Contraseña", "x");
  tocar("Entrar");
  await screen.findByText("Beto");
}

/** El evento es de Ana: al entrar Beto, el servidor responde 404. */
function eventoDeAna() {
  let deAna = true;
  return {
    [`GET ${EVENTO}`]: () =>
      deAna ? { status: 200, cuerpo: publicado() } : { status: 404, cuerpo: {} },
    "DELETE /api/admin/sesion/": () => {
      deAna = false;
      return { status: 204 };
    },
    "POST /api/admin/sesion/": BETO["POST /api/admin/sesion/"],
  };
}

const NO_ENCONTRADA = { name: "No encontramos esta página" };

test.each([
  ["editar", "PATCH", EVENTO, "Guardar"],
  ["cerrar apartados", "POST", CERRAR, "Cerrar apartados"],
])(
  "%s: la respuesta de la cuenta anterior no llega a la nueva",
  async (_caso, metodo, ruta, boton) => {
    servidorFalso({
      ...SESION,
      ...eventoDeAna(),
      [`${metodo} ${ruta}`]: { status: 200, cuerpo: cerrado({ nombre: "De Ana" }) },
    });
    const consultas = abrir("/admin/eventos/7");
    await enElEvento();
    const soltar = retener(metodo, ruta);
    tocar(boton);
    await waitFor(() => expect(consultas.isMutating()).toBe(1));

    await entrarComoBeto();
    await screen.findByRole("heading", NO_ENCONTRADA);
    soltar();
    await terminado(consultas);

    expect(screen.getByRole("heading", NO_ENCONTRADA)).toBeDefined();
    expect(screen.queryByText("De Ana")).toBeNull();
  },
);

test("crear: la respuesta de la cuenta anterior no llega a la nueva", async () => {
  servidorFalso({
    ...SESION,
    ...COBRO,
    ...BETO,
    [`POST ${LISTA}`]: { status: 201, cuerpo: evento() },
  });
  const consultas = abrir("/admin/eventos/nuevo");
  await screen.findByRole("heading", { name: "Crear evento" });
  const soltar = retener("POST", LISTA);
  tocar("Guardar");
  await screen.findByRole("button", { name: "Guardando…" });

  await entrarComoBeto();
  await screen.findByRole("heading", { name: "Crear evento" });
  expect(screen.queryByRole("status")).toBeNull();
  soltar();
  await terminado(consultas);

  expect(consultas.getQueryData(["eventos", 7])).toBeUndefined();
  expect(screen.getByRole("heading", { name: "Crear evento" })).toBeDefined();
});

test("RN-5: si cerrar queda sin respuesta y no se puede releer, guardar no reabre", async () => {
  let caido = false;
  const { peticiones } = servidorFalso({
    ...SESION,
    [`GET ${EVENTO}`]: () =>
      caido ? { status: 502, cuerpo: "boom" } : { status: 200, cuerpo: publicado() },
    [`POST ${CERRAR}`]: () => {
      caido = true;
      return { status: 502, cuerpo: "boom" };
    },
    [`PATCH ${EVENTO}`]: { status: 200, cuerpo: cerrado({ nombre: "Nuevo" }) },
  });
  abrir("/admin/eventos/7");
  await enElEvento();
  tocar("Cerrar apartados");
  await screen.findByRole("alert");

  poner("Nombre del evento", "Nuevo");
  tocar("Guardar");

  await screen.findByText("Guardamos los cambios.");
  expect(enviados(peticiones, "PATCH")[0]).not.toHaveProperty("cierre_apartados");
});

test.each([
  ["cambiado", "2026-07-14T18:00", "2026-07-14T18:00"],
  ["borrado", "", null],
])("un cierre %s sí se manda", async (_caso, escrito, esperado) => {
  const { peticiones } = servidorFalso({
    ...SESION,
    [`GET ${EVENTO}`]: {
      status: 200,
      cuerpo: evento({ cierre_apartados: "2026-07-15T01:00:00Z" }),
    },
    [`PATCH ${EVENTO}`]: { status: 200, cuerpo: evento() },
  });
  abrir("/admin/eventos/7");
  await enElEvento();

  poner(CIERRE, escrito);
  tocar("Guardar");

  await screen.findByText("Guardamos los cambios.");
  expect(enviados(peticiones, "PATCH")[0]).toMatchObject({ cierre_apartados: esperado });
});

// --- Duplicar (spec 0008, RN-6) ---

const DUPLICAR = `${EVENTO}duplicar/`;
const NUEVO = `${LISTA}9/`;
const AVISO_DUPLICADO =
  "Este es tu evento duplicado. Ponle fecha de inicio y revisa sus datos antes de publicarlo.";
const BUSCA_EL_BORRADOR =
  "No pudimos confirmar si se duplicó. Busca un borrador nuevo sin fecha en tus eventos antes de intentarlo otra vez.";
const NI_ACTUALIZAR =
  "No pudimos confirmar si se duplicó ni actualizar tus eventos. Recarga la página antes de intentarlo otra vez.";
const SIN_CONEXION =
  "No hay conexión. Cuando vuelva, revisa si ya hay un borrador nuevo antes de intentarlo otra vez.";

const duplicado = (extra: Record<string, unknown> = {}) =>
  evento({ id: 9, inicio: null, ...extra });
const DOS_EVENTOS = [evento({ id: 1, nombre: "Uno" }), evento()];

/** La lista con «Uno» y «Función privada»; duplicar esta última responde `respuesta`. */
function paraDuplicar(
  respuesta: { status: number; cuerpo?: unknown } = { status: 201, cuerpo: duplicado() },
  lista: () => { status: number; cuerpo?: unknown } = () => ({ status: 200, cuerpo: DOS_EVENTOS }),
) {
  return servidorFalso({
    ...SESION,
    ...COBRO,
    [`GET ${LISTA}`]: lista,
    [`POST ${DUPLICAR}`]: respuesta,
    [`GET ${NUEVO}`]: { status: 200, cuerpo: duplicado() },
  });
}

const boton = (nombre: string) => screen.getByRole("button", { name: nombre }) as HTMLButtonElement;
const tarjeta = (nombre: string) =>
  screen.getByRole("link", { name: nombre }).closest("li") as HTMLElement;
const listaCargada = () => screen.findByRole("link", { name: "Uno" });
const posts = (peticiones: { metodo: string; ruta: string }[]) =>
  peticiones.filter((p) => p.metodo === "POST").map((p) => p.ruta);
const lecturasDeLista = (peticiones: { metodo: string; ruta: string }[]) =>
  peticiones.filter((p) => p.metodo === "GET" && p.ruta === LISTA).length;

async function abrirListaYRetener() {
  const consultas = abrir("/admin");
  await listaCargada();
  const soltar = retener("POST", DUPLICAR);
  tocar("Duplicar Función privada");
  await screen.findByRole("button", { name: "Duplicando… Función privada" });
  return { consultas, soltar };
}

/** Sale de la lista y vuelve con los enlaces de la app, sin recargar. */
async function salirYVolver() {
  fireEvent.click(screen.getByRole("link", { name: "Crear evento" }));
  await screen.findByRole("heading", { name: "Crear evento" });
  irAlInicio();
  await listaCargada();
}

test("duplicar envía un solo POST, bloquea los demás y abre el borrador con el aviso", async () => {
  const { peticiones } = paraDuplicar();
  const { soltar } = await abrirListaYRetener();

  expect(boton("Duplicando… Función privada").disabled).toBe(true);
  expect(boton("Duplicando… Función privada").textContent).toBe("Duplicando…");
  expect(boton("Duplicar Uno").disabled).toBe(true);
  fireEvent.click(boton("Duplicar Uno"));
  soltar();

  const aviso = await screen.findByText(AVISO_DUPLICADO);
  await waitFor(() => expect(document.activeElement).toBe(aviso));
  expect(campo("Inicio").value).toBe("");
  expect(posts(peticiones)).toEqual([DUPLICAR]);
});

test("el botón sigue en «Duplicando…» hasta que la lista se relee y después abre", async () => {
  const { peticiones } = paraDuplicar();
  abrir("/admin");
  await listaCargada();
  const soltar = retener("GET", LISTA);

  tocar("Duplicar Función privada");
  await waitFor(() => expect(lecturasDeLista(peticiones)).toBe(2));

  expect(boton("Duplicando… Función privada").disabled).toBe(true);
  expect(screen.queryByText(AVISO_DUPLICADO)).toBeNull();
  soltar();
  await screen.findByText(AVISO_DUPLICADO);
});

test.each([
  ["cambiar un campo", () => poner("Nombre del evento", "Otro")],
  ["una acción", () => tocar("Publicar")],
  ["guardar", () => tocar("Guardar")],
])("el aviso del duplicado desaparece al %s", async (_caso, hacer) => {
  paraDuplicar();
  abrir("/admin");
  await listaCargada();
  tocar("Duplicar Función privada");
  await screen.findByText(AVISO_DUPLICADO);

  hacer();

  expect(screen.queryByText(AVISO_DUPLICADO)).toBeNull();
});

test("el aviso del duplicado no sale si el evento ya tiene fecha de inicio", async () => {
  servidorFalso({
    ...SESION,
    ...COBRO,
    [`GET ${LISTA}`]: { status: 200, cuerpo: DOS_EVENTOS },
    [`POST ${DUPLICAR}`]: { status: 201, cuerpo: evento({ id: 9 }) },
    [`GET ${NUEVO}`]: { status: 200, cuerpo: evento({ id: 9 }) },
  });
  abrir("/admin");
  await listaCargada();

  tocar("Duplicar Función privada");

  await screen.findByRole("heading", { name: "Función privada" });
  expect(screen.queryByText(AVISO_DUPLICADO)).toBeNull();
});

test("el aviso del duplicado no sale al abrir un evento desde la lista", async () => {
  servidorFalso({
    ...SESION,
    ...COBRO,
    [`GET ${LISTA}`]: { status: 200, cuerpo: [duplicado()] },
    [`GET ${NUEVO}`]: { status: 200, cuerpo: duplicado() },
  });
  abrir("/admin");

  fireEvent.click(await screen.findByRole("link", { name: "Función privada" }));

  await screen.findByRole("heading", { name: "Función privada" });
  expect(screen.queryByText(AVISO_DUPLICADO)).toBeNull();
});

test.each([
  ["un 502", { status: 502, cuerpo: "sin respuesta" }, BUSCA_EL_BORRADOR, 2],
  ["un 404", { status: 404, cuerpo: { detail: "No encontrado." } }, "No encontrado.", 1],
])("%s se avisa en la tarjeta tocada, con el foco", async (_caso, respuesta, mensaje, lecturas) => {
  const { peticiones } = paraDuplicar(respuesta);
  abrir("/admin");
  await listaCargada();

  tocar("Duplicar Función privada");

  const aviso = await within(tarjeta("Función privada")).findByRole("alert");
  expect(aviso.textContent).toBe(mensaje);
  await waitFor(() => expect(document.activeElement).toBe(aviso));
  // Junto al botón y antes de él.
  expect(aviso.nextElementSibling).toBe(boton("Duplicar Función privada"));
  expect(screen.getAllByRole("alert")).toHaveLength(1);
  expect(boton("Duplicar Función privada").disabled).toBe(false);
  expect(boton("Duplicar Uno").disabled).toBe(false);
  expect(lecturasDeLista(peticiones)).toBeGreaterThanOrEqual(lecturas);
});

test("tras un fallo dudoso no deja duplicar hasta releer la lista", async () => {
  const { peticiones } = paraDuplicar({ status: 502, cuerpo: "boom" });
  abrir("/admin");
  await listaCargada();
  const soltar = retener("GET", LISTA);

  tocar("Duplicar Función privada");
  await waitFor(() => expect(lecturasDeLista(peticiones)).toBe(2));

  expect(boton("Duplicando… Función privada").disabled).toBe(true);
  expect(boton("Duplicar Uno").disabled).toBe(true);
  expect(screen.queryByRole("alert")).toBeNull();
  soltar();
  await screen.findByText(BUSCA_EL_BORRADOR);
});

test("si tampoco se puede releer la lista, pide recargar", async () => {
  let caida = false;
  paraDuplicar({ status: 502, cuerpo: "boom" }, () =>
    caida ? { status: 502, cuerpo: "boom" } : { status: 200, cuerpo: DOS_EVENTOS },
  );
  abrir("/admin");
  await listaCargada();
  caida = true;

  tocar("Duplicar Función privada");

  const aviso = await within(tarjeta("Función privada")).findByRole("alert");
  expect(aviso.textContent).toBe(NI_ACTUALIZAR);
});

test("sin conexión lo dice y no pide recargar", async () => {
  let caida = false;
  paraDuplicar({ status: 502, cuerpo: "boom" }, () =>
    caida ? { status: 502, cuerpo: "boom" } : { status: 200, cuerpo: DOS_EVENTOS },
  );
  const { soltar } = await abrirListaYRetener();
  caida = true;

  act(() => onlineManager.setOnline(false));
  soltar();

  const aviso = await within(tarjeta("Función privada")).findByRole("alert");
  expect(aviso.textContent).toBe(SIN_CONEXION);
});

test("volver con un duplicado en curso espera y ofrece abrirlo sin cambiar de pantalla", async () => {
  const { peticiones } = paraDuplicar();
  const { soltar } = await abrirListaYRetener();

  await salirYVolver();

  expect(screen.getByRole("status").textContent).toBe("Duplicando tu evento…");
  expect(boton("Duplicar Uno").disabled).toBe(true);
  expect(boton("Duplicar Función privada").disabled).toBe(true);
  soltar();

  const hecho = await screen.findByText("Duplicamos Función privada.");
  // Con la lista desplazada quedaría fuera de la pantalla: toma el foco.
  await waitFor(() => expect(document.activeElement).toBe(hecho.closest('[role="status"]')));
  expect(screen.getByRole("heading", { name: "Tus eventos" })).toBeDefined();
  expect(boton("Duplicar Uno").disabled).toBe(false);
  fireEvent.click(screen.getByRole("link", { name: "Abrir el duplicado" }));
  await screen.findByText(AVISO_DUPLICADO);
  expect(posts(peticiones)).toEqual([DUPLICAR]);
});

test.each([
  ["con la persona de vuelta", true, { status: 502, cuerpo: "boom" }, BUSCA_EL_BORRADOR],
  ["antes de que vuelva", false, { status: 502, cuerpo: "boom" }, BUSCA_EL_BORRADOR],
  [
    "antes de que vuelva",
    false,
    { status: 404, cuerpo: { detail: "No encontrado." } },
    // Lejos de la tarjeta, el mensaje del servidor solo no diría qué falló.
    "No pudimos duplicar tu evento. No encontrado.",
  ],
])(
  "si duplicar falla %s, avisa arriba de la lista una sola vez",
  async (_caso, vuelveAntes, respuesta, mensaje) => {
    paraDuplicar(respuesta);
    const { consultas, soltar } = await abrirListaYRetener();
    fireEvent.click(screen.getByRole("link", { name: "Crear evento" }));
    await screen.findByRole("heading", { name: "Crear evento" });
    if (vuelveAntes) {
      irAlInicio();
      await screen.findByText("Duplicando tu evento…");
      soltar();
    } else {
      soltar();
      await terminado(consultas);
      irAlInicio();
    }

    const aviso = await screen.findByRole("alert");
    expect(aviso.textContent).toBe(mensaje);
    expect(aviso.closest("li")).toBeNull();
    // Con la lista desplazada quedaría fuera de la pantalla: toma el foco.
    await waitFor(() => expect(document.activeElement).toBe(aviso));

    await salirYVolver();
    expect(screen.queryByRole("alert")).toBeNull();
  },
);

test("duplicar otra vez quita los avisos de la visita anterior", async () => {
  paraDuplicar();
  const { soltar } = await abrirListaYRetener();
  await salirYVolver();
  soltar();
  await screen.findByText("Duplicamos Función privada.");
  const soltarOtro = retener("POST", DUPLICAR);

  tocar("Duplicar Función privada");

  await screen.findByRole("button", { name: "Duplicando… Función privada" });
  expect(screen.queryByText("Duplicamos Función privada.")).toBeNull();
  soltarOtro();
});

test("con un duplicado en curso, «Crear evento» muestra su formulario y no lo abre", async () => {
  paraDuplicar();
  const { consultas, soltar } = await abrirListaYRetener();

  fireEvent.click(screen.getByRole("link", { name: "Crear evento" }));
  await screen.findByRole("heading", { name: "Crear evento" });
  expect(campo("Nombre del evento").value).toBe("");
  soltar();
  await terminado(consultas);

  expect(screen.getByRole("heading", { name: "Crear evento" })).toBeDefined();
});

test("el aviso del duplicado no vuelve con «Atrás»", async () => {
  paraDuplicar();
  abrir("/admin");
  await listaCargada();
  tocar("Duplicar Función privada");
  await screen.findByText(AVISO_DUPLICADO);
  // La pantalla consume el aviso al reemplazar la ruta en un efecto: salir antes regresa al evento.
  await waitFor(() => expect(estadoDeRuta).toBeNull());
  irAlInicio();
  await listaCargada();

  act(() => irAtras());

  await screen.findByRole("heading", { name: "Función privada" });
  expect(screen.queryByText(AVISO_DUPLICADO)).toBeNull();
});

test("un fallo sin ver no se da por avisado mientras la lista carga", async () => {
  paraDuplicar({ status: 502, cuerpo: "boom" });
  const { consultas, soltar } = await abrirListaYRetener();
  fireEvent.click(screen.getByRole("link", { name: "Crear evento" }));
  await screen.findByRole("heading", { name: "Crear evento" });
  soltar();
  await terminado(consultas);
  // Como si la lista ya hubiera salido de la memoria.
  consultas.removeQueries({ queryKey: ["eventos"], exact: true });
  const soltarLista = retener("GET", LISTA);

  irAlInicio();
  await screen.findByText("Cargando…");
  fireEvent.click(screen.getByRole("link", { name: "Crear evento" }));
  await screen.findByRole("heading", { name: "Crear evento" });
  irAlInicio();
  soltarLista();

  expect((await screen.findByRole("alert")).textContent).toBe(BUSCA_EL_BORRADOR);
});

test("si la sesión caducó mientras duplicaba, al volver a entrar pide revisar", async () => {
  servidorFalso({
    ...SESION,
    ...COBRO,
    [`GET ${LISTA}`]: { status: 200, cuerpo: DOS_EVENTOS },
    [`POST ${DUPLICAR}`]: { status: 401, cuerpo: { detail: "Tu sesión caducó." } },
    "POST /api/admin/sesion/": { status: 200, cuerpo: { usuario: "ana", nombre: "Ana" } },
  });
  const consultas = abrir("/admin");
  conectarExpiracion(consultas);
  await listaCargada();

  tocar("Duplicar Función privada");
  fireEvent.change(await screen.findByLabelText("Usuario"), { target: { value: "ana" } });
  poner("Contraseña", "x");
  tocar("Entrar");
  await listaCargada();

  expect((await screen.findByRole("alert")).textContent).toBe(BUSCA_EL_BORRADOR);
});

test("tras releer la lista no la pide otra vez: el aviso no cambia", async () => {
  let lecturas = 0;
  const { peticiones } = paraDuplicar({ status: 502, cuerpo: "boom" }, () => {
    lecturas += 1;
    return lecturas <= 2 ? { status: 200, cuerpo: DOS_EVENTOS } : { status: 502, cuerpo: "boom" };
  });
  const consultas = abrir("/admin");
  await listaCargada();

  tocar("Duplicar Función privada");

  await screen.findByText(BUSCA_EL_BORRADOR);
  await waitFor(() => expect(consultas.isFetching()).toBe(0));
  expect(lecturasDeLista(peticiones)).toBe(2);
  expect(screen.getByRole("alert").textContent).toBe(BUSCA_EL_BORRADOR);
});

// --- Guardar sin conexión (issue #82) ---

const EN_ESPERA = "No hay conexión. Enviaremos tus cambios cuando vuelva; no cierres la página.";
const ESPERANDO = "Esperando conexión…";
const sinRed = () => act(() => onlineManager.setOnline(false));
const conRedDeNuevo = () => act(() => onlineManager.setOnline(true));
const escrituras = (peticiones: { metodo: string }[]) =>
  peticiones.filter((p) => p.metodo !== "GET").length;

async function duplicarSinRed() {
  const { peticiones } = paraDuplicar();
  const consultas = abrir("/admin");
  await listaCargada();
  sinRed();
  tocar("Duplicar Función privada");
  const aviso = await screen.findByText(EN_ESPERA);
  return { peticiones, consultas, aviso };
}

test("sin conexión, duplicar avisa en su tarjeta y se envía una sola vez al volver", async () => {
  const { peticiones, aviso } = await duplicarSinRed();

  expect(aviso.getAttribute("role")).toBe("alert");
  await waitFor(() => expect(document.activeElement).toBe(aviso));
  const enviar = boton(`${ESPERANDO} Función privada`);
  expect(enviar.textContent).toBe(ESPERANDO);
  expect(aviso.nextElementSibling).toBe(enviar);
  expect(enviar.disabled).toBe(true);
  expect(escrituras(peticiones)).toBe(0);
  conRedDeNuevo();

  await screen.findByText(AVISO_DUPLICADO);
  expect(posts(peticiones)).toEqual([DUPLICAR]);
});

test("salir y volver con el duplicado en pausa sigue avisando", async () => {
  const { peticiones } = await duplicarSinRed();

  await salirYVolver();

  expect(screen.getByRole("alert").textContent).toBe(EN_ESPERA);
  expect(screen.queryByText("Duplicando tu evento…")).toBeNull();
  expect(boton("Duplicar Uno").disabled).toBe(true);
  expect(escrituras(peticiones)).toBe(0);
  conRedDeNuevo();

  await screen.findByText("Duplicamos Función privada.");
  expect(screen.queryByText(EN_ESPERA)).toBeNull();
  expect(posts(peticiones)).toEqual([DUPLICAR]);
});

test("el duplicado en pausa se avisa aunque la lista ya no esté en memoria", async () => {
  const { consultas } = await duplicarSinRed();
  fireEvent.click(screen.getByRole("link", { name: "Crear evento" }));
  await screen.findByRole("heading", { name: "Crear evento" });
  consultas.removeQueries({ queryKey: ["eventos"], exact: true });

  irAlInicio();

  expect((await screen.findByRole("alert")).textContent).toBe(EN_ESPERA);
});

async function crearSinRed() {
  const { peticiones } = servidorFalso({
    ...SESION,
    ...COBRO,
    [`GET ${LISTA}`]: { status: 200, cuerpo: [] },
    [`POST ${LISTA}`]: { status: 201, cuerpo: evento() },
    [`GET ${EVENTO}`]: { status: 200, cuerpo: evento() },
  });
  // Se llega desde la lista: sin conexión no cargaría al volver.
  abrir("/admin");
  await screen.findByText("Aún no tienes eventos.");
  fireEvent.click(screen.getByRole("link", { name: "Crear evento" }));
  await screen.findByLabelText("Nombre del evento");
  poner("Nombre del evento", "Función privada");
  sinRed();
  tocar("Guardar");
  const aviso = await screen.findByText(EN_ESPERA);
  return { peticiones, aviso };
}

test("sin conexión, crear avisa junto al botón y se envía una sola vez al volver", async () => {
  const { peticiones, aviso } = await crearSinRed();

  expect(aviso.nextElementSibling).toBe(boton(ESPERANDO));
  expect(screen.queryByText("Guardando…")).toBeNull();
  expect(escrituras(peticiones)).toBe(0);
  conRedDeNuevo();

  await screen.findByRole("heading", { name: "Función privada" });
  expect(escrituras(peticiones)).toBe(1);
});

test("volver a «Crear evento» con el envío en pausa sigue avisando", async () => {
  const { peticiones } = await crearSinRed();
  irAlInicio();
  await screen.findByText("Aún no tienes eventos.");

  fireEvent.click(screen.getByRole("link", { name: "Crear evento" }));

  expect((await screen.findByRole("alert")).textContent).toBe(EN_ESPERA);
  expect(screen.queryByText("Guardando tu evento…")).toBeNull();
  conRedDeNuevo();

  await screen.findByRole("heading", { name: "Función privada" });
  expect(escrituras(peticiones)).toBe(1);
});

async function abrirDetalle() {
  const { peticiones } = servidorFalso({
    ...SESION,
    ...COBRO,
    [`GET ${LISTA}`]: { status: 200, cuerpo: [evento()] },
    [`GET ${EVENTO}`]: { status: 200, cuerpo: evento() },
    [`PATCH ${EVENTO}`]: { status: 200, cuerpo: evento({ nombre: "Nuevo" }) },
    [`POST ${EVENTO}publicar/`]: {
      status: 200,
      cuerpo: evento({ estado: "publicado", apartados_abiertos: true }),
    },
  });
  abrir("/admin");
  fireEvent.click(await screen.findByRole("link", { name: "Función privada" }));
  await screen.findByRole("heading", { name: "Función privada" });
  return peticiones;
}

test("sin conexión, editar avisa junto a «Guardar» y se envía una sola vez al volver", async () => {
  const peticiones = await abrirDetalle();
  poner("Nombre del evento", "Nuevo");
  sinRed();
  tocar("Guardar");

  const aviso = await screen.findByText(EN_ESPERA);
  expect(aviso.nextElementSibling).toBe(boton(ESPERANDO));
  expect(screen.getAllByText(EN_ESPERA)).toHaveLength(1);
  expect(escrituras(peticiones)).toBe(0);
  conRedDeNuevo();

  await screen.findByText("Guardamos los cambios.");
  expect(screen.queryByText(EN_ESPERA)).toBeNull();
  expect(escrituras(peticiones)).toBe(1);
});

test("sin conexión, publicar avisa junto a los botones y se envía una sola vez al volver", async () => {
  const peticiones = await abrirDetalle();
  sinRed();
  tocar("Publicar");

  const aviso = await screen.findByText(EN_ESPERA);
  expect(aviso.previousElementSibling?.contains(boton("Publicar"))).toBe(true);
  expect(screen.getAllByText(EN_ESPERA)).toHaveLength(1);
  expect(boton("Guardar").matches(":disabled")).toBe(true);
  expect(escrituras(peticiones)).toBe(0);
  conRedDeNuevo();

  await screen.findByText("Publicaste el evento.");
  expect(screen.queryByText(EN_ESPERA)).toBeNull();
  expect(escrituras(peticiones)).toBe(1);
});

test("salir y volver al evento con un cambio en pausa sigue avisando", async () => {
  const peticiones = await abrirDetalle();
  sinRed();
  tocar("Publicar");
  await screen.findByText(EN_ESPERA);
  irAlInicio();

  fireEvent.click(await screen.findByRole("link", { name: "Función privada" }));

  expect((await screen.findByRole("alert")).textContent).toBe(EN_ESPERA);
  expect(screen.queryByText("Guardando los cambios del evento…")).toBeNull();
  conRedDeNuevo();

  await screen.findByRole("heading", { name: "Función privada" });
  expect(escrituras(peticiones)).toBe(1);
});
