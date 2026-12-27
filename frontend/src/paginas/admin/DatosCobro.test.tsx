import { onlineManager, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "../../App";
import { alExpirarSesion } from "../../api/cliente";
import { conectarExpiracion } from "../../api/sesion";
import { ponerCookieCsrf, retener, servidorFalso } from "../../pruebas/servidor";

// Spec 0004: pantalla de datos de cobro (RN-3, RNF-10).
const ANA = { usuario: "ana", nombre: "Ana" };
const SESION = { "GET /api/admin/sesion/": { status: 200, cuerpo: ANA } };
const RUTA = "/api/admin/datos-cobro/";
const SIN_DATOS = { status: 404, cuerpo: { detail: "Aún no tienes datos de cobro." } };
const CLABE = "032180000118359719";
const GUARDADOS = {
  banco: "BBVA",
  titular: "Ana López",
  cuenta_o_clabe: CLABE,
  instrucciones: "Pon tu referencia en el concepto.",
};

afterEach(() => {
  vi.unstubAllGlobals();
  ponerCookieCsrf(null);
  alExpirarSesion(null);
  onlineManager.setOnline(true);
});

function abrir() {
  ponerCookieCsrf("token");
  const consultas = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={consultas}>
      <MemoryRouter initialEntries={["/admin/datos-cobro"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return consultas;
}

const campo = (nombre: string) => screen.getByLabelText(nombre) as HTMLInputElement;
const banco = () => campo("Banco");
const titular = () => campo("Titular de la cuenta");
const numero = () => campo("Cuenta, tarjeta o CLABE");
const instrucciones = () => campo("Instrucciones (opcional)");
const guardar = () => screen.getByRole("button", { name: "Guardar" });

function llenar(valores: Record<string, string>) {
  const campos: Record<string, () => HTMLInputElement> = { banco, titular, numero, instrucciones };
  for (const [nombre, valor] of Object.entries(valores)) {
    fireEvent.change((campos[nombre] as () => HTMLInputElement)(), { target: { value: valor } });
  }
}

test("sin datos (404) muestra el formulario vacío con su título", async () => {
  servidorFalso({ ...SESION, [`GET ${RUTA}`]: SIN_DATOS });
  abrir();

  expect(await screen.findByRole("heading", { name: "Datos de cobro" })).toBeDefined();
  expect(screen.getByText("Quien compra los verá después de apartar.")).toBeDefined();
  await screen.findByLabelText("Banco");
  expect([banco().value, titular().value, numero().value, instrucciones().value]).toEqual([
    "",
    "",
    "",
    "",
  ]);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByRole("status")).toBeNull();
});

test("con datos guardados el formulario sale lleno", async () => {
  servidorFalso({ ...SESION, [`GET ${RUTA}`]: { status: 200, cuerpo: GUARDADOS } });
  abrir();

  await screen.findByRole("heading", { name: "Datos de cobro" });
  await waitFor(() => expect(banco().value).toBe("BBVA"));
  expect(titular().value).toBe("Ana López");
  expect(numero().value).toBe(CLABE);
  expect(instrucciones().value).toBe("Pon tu referencia en el concepto.");
});

test("mientras carga dice «Cargando…»", async () => {
  servidorFalso({ ...SESION, [`GET ${RUTA}`]: SIN_DATOS });
  abrir();

  expect(await screen.findByText("Cargando…")).toBeDefined();
  await screen.findByLabelText("Banco");
});

test("si el GET falla muestra el mensaje y no el formulario", async () => {
  servidorFalso({ ...SESION, [`GET ${RUTA}`]: { status: 500, cuerpo: "boom" } });
  abrir();

  const alerta = await screen.findByRole("alert");
  expect(alerta.textContent).toBe(
    "Algo salió mal de nuestro lado. Inténtalo de nuevo en un momento.",
  );
  expect(screen.queryByLabelText("Banco")).toBeNull();
});

test("los campos ayudan al teclado del teléfono y explican qué escribir", async () => {
  servidorFalso({ ...SESION, [`GET ${RUTA}`]: SIN_DATOS });
  abrir();
  await screen.findByLabelText("Banco");

  expect(numero().getAttribute("inputmode")).toBe("numeric");
  expect(numero().getAttribute("autocomplete")).toBe("off");
  expect(titular().getAttribute("autocomplete")).toBe("name");
  expect(banco().getAttribute("autocomplete")).toBe("off");
  expect(instrucciones().tagName).toBe("TEXTAREA");
  const ayuda = screen.getByText(
    "Cuenta de 10 u 11 dígitos, tarjeta de 16 o CLABE de 18. Puedes usar espacios o guiones.",
  );
  expect(numero().getAttribute("aria-describedby")).toContain(ayuda.id);
  expect(
    screen.getByText("Por ejemplo: escribe tu referencia en el concepto. Hasta 500 caracteres."),
  ).toBeDefined();
});

// RN-3: guardar manda los cuatro campos con CSRF y muestra cómo quedó el número.
test("guardar envía el PUT con los cuatro campos y el token CSRF", async () => {
  const { peticiones } = servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: SIN_DATOS,
    [`PUT ${RUTA}`]: { status: 200, cuerpo: GUARDADOS },
  });
  abrir();
  await screen.findByLabelText("Banco");

  llenar({
    banco: "BBVA",
    titular: "Ana López",
    numero: "0321 8000-0118 3597 19",
    instrucciones: "Pon tu referencia en el concepto.",
  });
  fireEvent.click(guardar());

  expect(await screen.findByRole("status")).toBeDefined();
  const envio = peticiones.find((p) => p.metodo === "PUT");
  expect(envio?.cuerpo).toEqual({
    banco: "BBVA",
    titular: "Ana López",
    cuenta_o_clabe: "0321 8000-0118 3597 19",
    instrucciones: "Pon tu referencia en el concepto.",
  });
  expect(envio?.csrf).toBe("token");
});

test("tras guardar muestra el aviso y el número normalizado de la respuesta", async () => {
  servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: SIN_DATOS,
    [`PUT ${RUTA}`]: { status: 200, cuerpo: GUARDADOS },
  });
  abrir();
  await screen.findByLabelText("Banco");

  llenar({ banco: " BBVA ", titular: "Ana López", numero: "0321 8000-0118 3597 19" });
  fireEvent.click(guardar());

  expect((await screen.findByRole("status")).textContent).toBe("Guardamos tus datos de cobro.");
  expect(banco().value).toBe("BBVA");
  expect(numero().value).toBe(CLABE);
  expect(instrucciones().value).toBe("Pon tu referencia en el concepto.");
});

test("el aviso de guardado se quita al volver a editar", async () => {
  servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: SIN_DATOS,
    [`PUT ${RUTA}`]: { status: 200, cuerpo: GUARDADOS },
  });
  abrir();
  await screen.findByLabelText("Banco");
  llenar({ banco: "BBVA", titular: "Ana López", numero: CLABE });
  fireEvent.click(guardar());
  await screen.findByRole("status");

  llenar({ banco: "Banorte" });

  expect(screen.queryByRole("status")).toBeNull();
});

test("no valida en el cliente: un formulario vacío se envía y decide el servidor", async () => {
  const { peticiones } = servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: SIN_DATOS,
    [`PUT ${RUTA}`]: { status: 400, cuerpo: { banco: ["Escribe el nombre del banco."] } },
  });
  abrir();
  await screen.findByLabelText("Banco");

  fireEvent.click(guardar());

  await screen.findByText("Escribe el nombre del banco.");
  expect(peticiones.find((p) => p.metodo === "PUT")?.cuerpo).toEqual({
    banco: "",
    titular: "",
    cuenta_o_clabe: "",
    instrucciones: "",
  });
});

test("un 400 pone cada mensaje bajo su campo, lo marca y lleva el foco al primero", async () => {
  servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: SIN_DATOS,
    [`PUT ${RUTA}`]: {
      status: 400,
      cuerpo: {
        cuenta_o_clabe: ["Revisa la CLABE: no es válida."],
        banco: ["Escribe el nombre del banco."],
      },
    },
  });
  abrir();
  await screen.findByLabelText("Banco");
  llenar({ titular: "Ana López", numero: "032180000118359718" });

  fireEvent.click(guardar());

  const errorBanco = await screen.findByText("Escribe el nombre del banco.");
  const errorNumero = screen.getByText("Revisa la CLABE: no es válida.");
  expect(banco().getAttribute("aria-invalid")).toBe("true");
  expect(banco().getAttribute("aria-describedby")).toContain(errorBanco.id);
  expect(numero().getAttribute("aria-invalid")).toBe("true");
  expect(numero().getAttribute("aria-describedby")).toContain(errorNumero.id);
  expect(titular().getAttribute("aria-invalid")).toBeNull();
  expect(instrucciones().getAttribute("aria-invalid")).toBeNull();
  // El foco va al primero en el orden del formulario, no al primero que mandó el servidor.
  expect(document.activeElement).toBe(banco());
  // Los mensajes van por campo: no hay un aviso general ni se pierde lo escrito.
  expect(screen.queryByRole("alert")).toBeNull();
  expect(numero().value).toBe("032180000118359718");
});

test("el foco va al campo con error aunque no sea el primero", async () => {
  servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: SIN_DATOS,
    [`PUT ${RUTA}`]: {
      status: 400,
      cuerpo: { instrucciones: ["Las instrucciones pueden tener hasta 500 caracteres."] },
    },
  });
  abrir();
  await screen.findByLabelText("Banco");

  fireEvent.click(guardar());

  await screen.findByText("Las instrucciones pueden tener hasta 500 caracteres.");
  expect(document.activeElement).toBe(instrucciones());
});

test("el error de un campo se quita al guardar de nuevo con éxito", async () => {
  let intento = 0;
  servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: SIN_DATOS,
    [`PUT ${RUTA}`]: () => {
      intento += 1;
      return intento === 1
        ? { status: 400, cuerpo: { banco: ["Escribe el nombre del banco."] } }
        : { status: 200, cuerpo: GUARDADOS };
    },
  });
  abrir();
  await screen.findByLabelText("Banco");
  fireEvent.click(guardar());
  await screen.findByText("Escribe el nombre del banco.");

  llenar({ banco: "BBVA", titular: "Ana López", numero: CLABE });
  fireEvent.click(guardar());

  await screen.findByRole("status");
  expect(screen.queryByText("Escribe el nombre del banco.")).toBeNull();
  expect(banco().getAttribute("aria-invalid")).toBeNull();
});

test("un 500 muestra el mensaje general con role alert, sin marcar campos", async () => {
  servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: SIN_DATOS,
    [`PUT ${RUTA}`]: { status: 500, cuerpo: "boom" },
  });
  abrir();
  await screen.findByLabelText("Banco");
  llenar({ banco: "BBVA", titular: "Ana López", numero: CLABE });

  fireEvent.click(guardar());

  const alerta = await screen.findByRole("alert");
  expect(alerta.textContent).toBe(
    "Algo salió mal de nuestro lado. Inténtalo de nuevo en un momento.",
  );
  expect(banco().getAttribute("aria-invalid")).toBeNull();
  expect(banco().value).toBe("BBVA");
});

test("un 403 de CSRF se muestra con role alert", async () => {
  const mensaje = "No pudimos verificar tu petición. Recarga la página e inténtalo de nuevo.";
  servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: SIN_DATOS,
    [`PUT ${RUTA}`]: { status: 403, cuerpo: { detail: mensaje } },
  });
  abrir();
  await screen.findByLabelText("Banco");

  fireEvent.click(guardar());

  expect((await screen.findByRole("alert")).textContent).toBe(mensaje);
});

test("un fallo de red al guardar se muestra en español", async () => {
  servidorFalso({ ...SESION, [`GET ${RUTA}`]: SIN_DATOS });
  abrir();
  await screen.findByLabelText("Banco");
  const base = globalThis.fetch;
  vi.stubGlobal("fetch", (entrada: Request) =>
    entrada.method === "PUT" ? Promise.reject(new TypeError("Failed to fetch")) : base(entrada),
  );

  fireEvent.click(guardar());

  expect((await screen.findByRole("alert")).textContent).toBe(
    "No pudimos conectar. Revisa tu conexión e inténtalo de nuevo.",
  );
});

/** Cuáles de los cuatro campos se pueden editar. */
const editables = () =>
  [banco(), titular(), numero(), instrucciones()].map((c) => !c.matches(":disabled"));
const NINGUNO = [false, false, false, false];
const TODOS = [true, true, true, true];

test("mientras envía, los campos y el botón se bloquean, y tras guardar se liberan", async () => {
  servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: SIN_DATOS,
    [`PUT ${RUTA}`]: { status: 200, cuerpo: GUARDADOS },
  });
  abrir();
  await screen.findByLabelText("Banco");
  const soltar = retener("PUT");

  fireEvent.click(guardar());

  const enviando = await screen.findByRole("button", { name: "Guardando…" });
  expect((enviando as HTMLButtonElement).disabled).toBe(true);
  expect(editables()).toEqual(NINGUNO);
  soltar();
  expect(await screen.findByRole("status")).toBeDefined();
  expect(editables()).toEqual(TODOS);
  expect(banco().value).toBe("BBVA");
  expect((guardar() as HTMLButtonElement).disabled).toBe(false);
});

test("tras un 400 los campos se liberan, con lo escrito y el foco en el primer error", async () => {
  servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: SIN_DATOS,
    [`PUT ${RUTA}`]: { status: 400, cuerpo: { titular: ["Escribe el nombre del titular."] } },
  });
  abrir();
  await screen.findByLabelText("Banco");
  llenar({ banco: "BBVA", numero: CLABE });
  const soltar = retener("PUT");

  fireEvent.click(guardar());

  await screen.findByRole("button", { name: "Guardando…" });
  expect(editables()).toEqual(NINGUNO);
  soltar();
  await screen.findByText("Escribe el nombre del titular.");
  expect(editables()).toEqual(TODOS);
  expect([banco().value, numero().value]).toEqual(["BBVA", CLABE]);
  expect(document.activeElement).toBe(titular());
});

test("tras un 500 los campos se liberan", async () => {
  servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: SIN_DATOS,
    [`PUT ${RUTA}`]: { status: 500, cuerpo: "boom" },
  });
  abrir();
  await screen.findByLabelText("Banco");
  const soltar = retener("PUT");

  fireEvent.click(guardar());

  await screen.findByRole("button", { name: "Guardando…" });
  expect(editables()).toEqual(NINGUNO);
  soltar();
  await screen.findByRole("alert");
  expect(editables()).toEqual(TODOS);
});

// --- Salir y volver con un guardado en curso (RN-3, issue #64) ---

const NUEVOS = { ...GUARDADOS, banco: "Banorte" };
const EVENTOS = { "GET /api/admin/eventos/": { status: 200, cuerpo: [] } };
const LEIDOS = { status: 200, cuerpo: GUARDADOS };

const salirYVolver = () => {
  fireEvent.click(screen.getByRole("link", { name: "Sala llena" }));
  fireEvent.click(screen.getByRole("link", { name: "Datos de cobro" }));
};

async function guardarSinEsperar() {
  llenar({ banco: "Banorte" });
  fireEvent.click(guardar());
  await screen.findByRole("button", { name: "Guardando…" });
}

test("al volver con un guardado en curso no deja editar y al terminar muestra lo guardado", async () => {
  servidorFalso({
    ...SESION,
    ...EVENTOS,
    [`GET ${RUTA}`]: LEIDOS,
    [`PUT ${RUTA}`]: { status: 200, cuerpo: NUEVOS },
  });
  abrir();
  await screen.findByLabelText("Banco");
  const soltar = retener("PUT");
  await guardarSinEsperar();

  salirYVolver();

  expect((await screen.findByRole("status")).textContent).toBe("Guardando tus datos de cobro…");
  expect(screen.queryByLabelText("Banco")).toBeNull();
  expect(screen.queryByRole("button", { name: "Guardar" })).toBeNull();

  soltar();
  await screen.findByLabelText("Banco");
  expect(banco().value).toBe("Banorte");
  expect(editables()).toEqual(TODOS);
  expect(screen.queryByRole("status")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
});

test("una lectura vieja que llega después del guardado no lo pisa", async () => {
  let enServidor = GUARDADOS;
  const { peticiones } = servidorFalso({
    ...SESION,
    ...EVENTOS,
    [`GET ${RUTA}`]: () => ({ status: 200, cuerpo: enServidor }),
    [`PUT ${RUTA}`]: { status: 200, cuerpo: NUEVOS },
  });
  abrir();
  await screen.findByLabelText("Banco");
  const soltarPut = retener("PUT");
  const soltarGet = retener("GET");
  await guardarSinEsperar();
  salirYVolver();
  const lecturas = () => peticiones.filter((p) => p.metodo === "GET" && p.ruta === RUTA);
  await waitFor(() => expect(lecturas()).toHaveLength(2));

  soltarPut();
  await waitFor(() => expect(banco().value).toBe("Banorte"));
  enServidor = NUEVOS;
  await act(async () => {
    soltarGet();
    await new Promise((resolver) => setTimeout(resolver, 0));
  });
  salirYVolver();

  await screen.findByLabelText("Banco");
  expect(banco().value).toBe("Banorte");
});

test("si el guardado que seguía en curso falla, lo dice y deja guardar de nuevo", async () => {
  let intento = 0;
  servidorFalso({
    ...SESION,
    ...EVENTOS,
    [`GET ${RUTA}`]: LEIDOS,
    [`PUT ${RUTA}`]: () => {
      intento += 1;
      return intento === 1 ? { status: 500, cuerpo: "boom" } : { status: 200, cuerpo: NUEVOS };
    },
  });
  abrir();
  await screen.findByLabelText("Banco");
  const soltar = retener("PUT");
  await guardarSinEsperar();
  salirYVolver();
  await screen.findByText("Guardando tus datos de cobro…");

  soltar();

  expect((await screen.findByRole("alert")).textContent).toBe(
    "No pudimos confirmar tus últimos cambios. Revisa los datos antes de guardar.",
  );
  expect(banco().value).toBe("BBVA");
  llenar({ banco: "Banorte" });
  fireEvent.click(guardar());
  expect(await screen.findByText("Guardamos tus datos de cobro.")).toBeDefined();
  expect(screen.queryByRole("alert")).toBeNull();
});

// RNF-2: la respuesta de un guardado de otra cuenta no entra a la caché de la actual.
test("el guardado de la cuenta anterior no llega a la nueva", async () => {
  const BETO = { usuario: "beto", nombre: "Beto" };
  const DE_BETO = { ...GUARDADOS, banco: "HSBC", titular: "Beto Ruiz" };
  let enServidor = GUARDADOS;
  servidorFalso({
    ...SESION,
    ...EVENTOS,
    "DELETE /api/admin/sesion/": { status: 204 },
    "POST /api/admin/sesion/": () => {
      enServidor = DE_BETO;
      return { status: 200, cuerpo: BETO };
    },
    [`GET ${RUTA}`]: () => ({ status: 200, cuerpo: enServidor }),
    [`PUT ${RUTA}`]: { status: 200, cuerpo: NUEVOS },
  });
  const consultas = abrir();
  await screen.findByLabelText("Banco");
  const soltar = retener("PUT");
  await guardarSinEsperar();

  fireEvent.click(screen.getByRole("button", { name: "Cerrar sesión" }));
  fireEvent.change(await screen.findByLabelText("Usuario"), { target: { value: "beto" } });
  fireEvent.change(screen.getByLabelText("Contraseña"), { target: { value: "x" } });
  fireEvent.click(screen.getByRole("button", { name: "Entrar" }));
  await screen.findByText("Beto");
  if (!screen.queryByRole("heading", { name: "Datos de cobro" })) {
    fireEvent.click(screen.getByRole("link", { name: "Datos de cobro" }));
  }
  await waitFor(() => expect(banco().value).toBe("HSBC"));

  soltar();
  await waitFor(() => expect(consultas.isMutating()).toBe(0));
  salirYVolver();

  await screen.findByLabelText("Banco");
  expect(banco().value).toBe("HSBC");
});

test("si falla sin respuesta clara, al volver muestra lo que el servidor sí guardó", async () => {
  let enServidor = GUARDADOS;
  const { peticiones } = servidorFalso({
    ...SESION,
    ...EVENTOS,
    [`GET ${RUTA}`]: () => ({ status: 200, cuerpo: enServidor }),
    [`PUT ${RUTA}`]: { status: 502, cuerpo: "sin respuesta" },
  });
  abrir();
  await screen.findByLabelText("Banco");
  const soltar = retener("PUT");
  await guardarSinEsperar();
  salirYVolver();
  const lecturas = () => peticiones.filter((p) => p.metodo === "GET" && p.ruta === RUTA);
  await waitFor(() => expect(lecturas()).toHaveLength(2));

  enServidor = NUEVOS;
  soltar();

  await screen.findByRole("alert");
  expect(banco().value).toBe("Banorte");
});

test("si el guardado falla antes de volver, avisa al volver una sola vez", async () => {
  servidorFalso({
    ...SESION,
    ...EVENTOS,
    [`GET ${RUTA}`]: LEIDOS,
    [`PUT ${RUTA}`]: { status: 500, cuerpo: "boom" },
  });
  const consultas = abrir();
  await screen.findByLabelText("Banco");
  const soltar = retener("PUT");
  await guardarSinEsperar();
  fireEvent.click(screen.getByRole("link", { name: "Sala llena" }));
  soltar();
  await waitFor(() => expect(consultas.isMutating()).toBe(0));

  fireEvent.click(screen.getByRole("link", { name: "Datos de cobro" }));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "No pudimos confirmar tus últimos cambios. Revisa los datos antes de guardar.",
  );

  salirYVolver();
  await screen.findByLabelText("Banco");
  expect(screen.queryByRole("alert")).toBeNull();
});

// RNF-2: lo guardado, con la CLABE, no se queda en memoria al cerrar sesión.
test("al cerrar sesión se olvida lo guardado", async () => {
  servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: LEIDOS,
    [`PUT ${RUTA}`]: { status: 200, cuerpo: GUARDADOS },
    "DELETE /api/admin/sesion/": { status: 204 },
  });
  const consultas = abrir();
  await screen.findByLabelText("Banco");
  fireEvent.click(guardar());
  await screen.findByText("Guardamos tus datos de cobro.");

  fireEvent.click(screen.getByRole("button", { name: "Cerrar sesión" }));
  await screen.findByLabelText("Usuario");
  await waitFor(() => expect(consultas.isMutating()).toBe(0));

  const enMemoria = consultas
    .getMutationCache()
    .getAll()
    .map((m) => m.state);
  expect(JSON.stringify(enMemoria)).not.toContain(CLABE);
});

// Lo que termina cuando la sesión ya cambió tampoco se queda en memoria (RNF-2).
test.each([
  ["sin que entre nadie", false],
  ["con otra cuenta dentro", true],
])("un guardado que termina tras cerrar sesión se olvida, %s", async (_caso, entraOtra) => {
  servidorFalso({
    ...SESION,
    ...EVENTOS,
    [`GET ${RUTA}`]: LEIDOS,
    [`PUT ${RUTA}`]: { status: 200, cuerpo: GUARDADOS },
    "DELETE /api/admin/sesion/": { status: 204 },
    "POST /api/admin/sesion/": { status: 200, cuerpo: { usuario: "beto", nombre: "Beto" } },
  });
  const consultas = abrir();
  await screen.findByLabelText("Banco");
  const soltar = retener("PUT");
  await guardarSinEsperar();
  fireEvent.click(screen.getByRole("button", { name: "Cerrar sesión" }));
  await screen.findByLabelText("Usuario");
  if (entraOtra) {
    await entrar("beto");
  }

  soltar();
  await waitFor(() => expect(consultas.isMutating()).toBe(0));

  const enMemoria = consultas
    .getMutationCache()
    .getAll()
    .map((m) => [m.state.variables, m.state.data]);
  expect(JSON.stringify(enMemoria)).not.toContain(CLABE);
});

// Lo enviado y lo respondido en cada guardado, con la CLABE dentro.
const enMemoria = (consultas: QueryClient) =>
  JSON.stringify(
    consultas
      .getMutationCache()
      .getAll()
      .map((m) => [m.state.variables, m.state.data]),
  );
const SIN_CONFIRMAR =
  "No pudimos confirmar tus últimos cambios. Revisa los datos antes de guardar.";
const CADUCADA = { status: 401, cuerpo: { detail: "Tu sesión terminó." } };
const ENTRAR_ANA = { "POST /api/admin/sesion/": { status: 200, cuerpo: ANA } };

test("si la sesión caducó al guardar, no queda lo enviado y al volver a entrar lo avisa", async () => {
  servidorFalso({ ...SESION, ...ENTRAR_ANA, [`GET ${RUTA}`]: LEIDOS, [`PUT ${RUTA}`]: CADUCADA });
  const consultas = abrir();
  conectarExpiracion(consultas);
  await screen.findByLabelText("Banco");
  const soltar = retener("PUT");
  await guardarSinEsperar();
  const [enviado] = consultas.getMutationCache().getAll();

  soltar();
  await screen.findByLabelText("Usuario");
  await waitFor(() => expect(consultas.isMutating()).toBe(0));

  // No basta con vaciar sus campos: se descarta entero.
  expect(consultas.getMutationCache().getAll()).not.toContain(enviado);
  expect(enMemoria(consultas)).not.toContain(CLABE);
  await entrar("ana");
  expect((await screen.findByRole("alert")).textContent).toBe(SIN_CONFIRMAR);
});

test.each([
  ["ya guardado", 200, false],
  ["que falló sin verse", 500, true],
])(
  "si otra petición halla la sesión caducada, borra lo enviado de un guardado %s",
  async (_caso, status, avisa) => {
    let caducada = false;
    servidorFalso({
      ...SESION,
      ...ENTRAR_ANA,
      "GET /api/admin/eventos/": () => (caducada ? CADUCADA : { status: 200, cuerpo: [] }),
      [`GET ${RUTA}`]: LEIDOS,
      [`PUT ${RUTA}`]: { status, cuerpo: GUARDADOS },
    });
    const consultas = abrir();
    conectarExpiracion(consultas);
    await screen.findByLabelText("Banco");
    const soltar = retener("PUT");
    await guardarSinEsperar();
    fireEvent.click(screen.getByRole("link", { name: "Sala llena" }));
    soltar();
    await waitFor(() => expect(consultas.isMutating()).toBe(0));

    caducada = true;
    fireEvent.click(await screen.findByRole("link", { name: "Crear evento" }));
    fireEvent.click(screen.getByRole("link", { name: "Sala llena" }));
    await screen.findByLabelText("Usuario");

    expect(enMemoria(consultas)).not.toContain(CLABE);
    caducada = false;
    await entrar("ana");
    fireEvent.click(screen.getByRole("link", { name: "Datos de cobro" }));
    await screen.findByLabelText("Banco");
    expect(screen.queryByRole("alert")?.textContent).toBe(avisa ? SIN_CONFIRMAR : undefined);
  },
);

async function entrar(usuario: string) {
  fireEvent.change(screen.getByLabelText("Usuario"), { target: { value: usuario } });
  fireEvent.change(screen.getByLabelText("Contraseña"), { target: { value: "x" } });
  fireEvent.click(screen.getByRole("button", { name: "Entrar" }));
  await screen.findByRole("button", { name: "Cerrar sesión" });
}

// Issue #82: un guardado en pausa por falta de red.
const EN_ESPERA = "No hay conexión. Enviaremos tus cambios cuando vuelva; no cierres la página.";
const ESPERANDO = "Esperando conexión…";
const sinRed = () => act(() => onlineManager.setOnline(false));
const conRedDeNuevo = () => act(() => onlineManager.setOnline(true));

async function guardarSinRed() {
  const { peticiones } = servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: SIN_DATOS,
    [`PUT ${RUTA}`]: { status: 200, cuerpo: GUARDADOS },
  });
  abrir();
  await screen.findByLabelText("Banco");
  llenar({ banco: "BBVA", titular: "Ana López", numero: CLABE });
  sinRed();
  fireEvent.click(guardar());
  const aviso = await screen.findByText(EN_ESPERA);
  const envios = () => peticiones.filter((x) => x.metodo === "PUT").length;
  return { envios, aviso };
}

test("sin conexión, avisa junto al botón y se envía una sola vez al volver", async () => {
  const { envios, aviso } = await guardarSinRed();

  expect(aviso.getAttribute("role")).toBe("alert");
  await waitFor(() => expect(document.activeElement).toBe(aviso));
  expect(aviso.nextElementSibling).toBe(screen.getByRole("button", { name: ESPERANDO }));
  expect(screen.queryByText("Guardando…")).toBeNull();
  expect(envios()).toBe(0);
  conRedDeNuevo();

  await screen.findByText("Guardamos tus datos de cobro.");
  expect(screen.queryByText(EN_ESPERA)).toBeNull();
  expect(envios()).toBe(1);
});

test("salir y volver con los datos en pausa sigue avisando", async () => {
  const { envios } = await guardarSinRed();
  fireEvent.click(screen.getByRole("link", { name: "Sala llena" }));
  await screen.findByRole("heading", { name: "Tus eventos" });

  fireEvent.click(screen.getByRole("link", { name: "Datos de cobro" }));

  expect(await screen.findByText(EN_ESPERA)).toBeDefined();
  expect(screen.queryByText("Guardando tus datos de cobro…")).toBeNull();
  expect(envios()).toBe(0);
  conRedDeNuevo();

  await screen.findByLabelText("Banco");
  expect(screen.queryByText(EN_ESPERA)).toBeNull();
  expect(envios()).toBe(1);
});
