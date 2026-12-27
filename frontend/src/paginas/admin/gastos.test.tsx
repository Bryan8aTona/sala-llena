import { onlineManager, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "../../App";
import { alExpirarSesion } from "../../api/cliente";
import type { components } from "../../api/esquema";
import { type Peticion, ponerCookieCsrf, retener, servidorFalso } from "../../pruebas/servidor";

// Issue #21: pantalla de gastos del evento (RN-7, RNF-4, RNF-11).
const RUTA = "/api/admin/eventos/7/gastos/";

const EVENTO = {
  id: 7,
  nombre: "Función de prueba",
  estado: "borrador",
  precio_base: "150.00",
  inicio: null,
  cierre_apartados: null,
  apartados_abiertos: false,
  modalidad: null,
};

type Gasto = components["schemas"]["Gasto"];
type Pedido = components["schemas"]["AgregarGasto"];
type Cambios = components["schemas"]["PatchedEditarGasto"];
type Falla = { status: number; cuerpo?: unknown; guarda?: boolean };

const conDosCifras = (monto: string) => Number(monto).toFixed(2);

/** Un servidor con memoria, como el real: la clave repetida no suma dos veces. */
function servidor() {
  const todos: Gasto[] = [];
  const porClave = new Map<string, Gasto>();
  /** Respuestas que se usan en lugar de la normal al escribir, en orden. `guarda`: sí se hace. */
  const fallas: Falla[] = [];

  const vigentes = () => todos.filter((x) => !x.anulado).sort((a, b) => b.id - a.id);
  const total = () => vigentes().reduce((suma, x) => suma + Number(x.monto), 0);
  const listar = () => ({
    status: 200,
    cuerpo: { gastos: vigentes().map((x) => ({ ...x })), total: total().toFixed(2) },
  });

  function crear(concepto: string, monto: string): Gasto {
    const gasto = {
      id: todos.length + 1,
      concepto: concepto.trim(),
      monto: conDosCifras(monto),
      anulado: false,
    };
    todos.push(gasto);
    // Las rutas de cada gasto existen en cuanto existe el gasto.
    rutas[`PATCH ${RUTA}${gasto.id}/`] = ({ cuerpo }) => escribir(() => editar(gasto, cuerpo));
    rutas[`POST ${RUTA}${gasto.id}/anular/`] = () =>
      escribir(() => {
        gasto.anulado = true;
        return { status: 200, cuerpo: { ...gasto } };
      });
    return gasto;
  }

  function escribir(hacer: () => { status: number; cuerpo?: unknown }) {
    const falla = fallas.shift();
    if (!falla) return hacer();
    if (falla.guarda) hacer();
    return falla;
  }

  function editar(gasto: Gasto, cuerpo: unknown) {
    if (gasto.anulado) {
      const detail = "Este gasto está anulado y ya no se puede editar.";
      return { status: 409, cuerpo: { detail, gasto: { ...gasto } } };
    }
    const cambios = cuerpo as Cambios;
    if (cambios.concepto !== undefined) gasto.concepto = cambios.concepto.trim();
    if (cambios.monto !== undefined) gasto.monto = conDosCifras(cambios.monto);
    return { status: 200, cuerpo: { ...gasto } };
  }

  function agregar({ cuerpo }: Peticion) {
    const { clave, concepto, monto } = cuerpo as Pedido;
    return escribir(() => {
      const previo = porClave.get(clave);
      if (previo) {
        if (previo.concepto === concepto.trim() && previo.monto === conDosCifras(monto)) {
          return { status: 200, cuerpo: { ...previo } };
        }
        const detail = "Este gasto ya se registró con otros datos.";
        return { status: 409, cuerpo: { detail, gasto: { ...previo } } };
      }
      const gasto = crear(concepto, monto);
      porClave.set(clave, gasto);
      return { status: 201, cuerpo: { ...gasto } };
    });
  }

  const rutas: Parameters<typeof servidorFalso>[0] = {
    "GET /api/admin/sesion/": { status: 200, cuerpo: { usuario: "ana", nombre: "Ana" } },
    "GET /api/admin/eventos/7/": { status: 200, cuerpo: EVENTO },
    [`GET ${RUTA}`]: listar,
    [`POST ${RUTA}`]: agregar,
  };
  const { peticiones } = servidorFalso(rutas);

  const escrituras = () => peticiones.filter((x) => x.metodo !== "GET");
  const enviado = (n: number) =>
    peticiones.filter((x) => x.metodo === "POST" && x.ruta === RUTA)[n]?.cuerpo as Pedido;

  return { peticiones, escrituras, enviado, crear, todos, fallas };
}

afterEach(() => {
  vi.unstubAllGlobals();
  ponerCookieCsrf(null);
  alExpirarSesion(null);
  onlineManager.setOnline(true);
});

function abrir(ruta = "/admin/eventos/7/gastos") {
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

const alta = () => within(screen.getByRole("form", { name: "Agregar gasto" }));
const fila = (concepto: string) =>
  within(screen.getByRole("form", { name: `Editar el gasto ${concepto}` }));
const campo = (donde: ReturnType<typeof alta>, nombre: string) =>
  donde.getByLabelText(nombre) as HTMLInputElement;
const poner = (donde: ReturnType<typeof alta>, nombre: string, valor: string) =>
  fireEvent.change(campo(donde, nombre), { target: { value: valor } });
const boton = (nombre: string | RegExp) =>
  screen.getByRole("button", { name: nombre }) as HTMLButtonElement;
const tocar = (nombre: string | RegExp) => fireEvent.click(boton(nombre));
const texto = (buscado: string | RegExp) => screen.findByText(buscado);
const agregar = () => tocar("Agregar gasto");
const enfocado = (elemento: () => Element) =>
  waitFor(() => expect(document.activeElement).toBe(elemento()));
const titulo = () => screen.getByRole("heading", { name: "Gastos registrados" });

async function cargada() {
  await screen.findByRole("button", { name: "Agregar gasto" });
}

function llenar(concepto: string, monto: string) {
  poner(alta(), "Concepto", concepto);
  poner(alta(), "Monto", monto);
}

/** Con «Renta» de $5,000 ya guardada. */
async function conRenta() {
  const s = servidor();
  s.crear("Renta", "5000");
  const consultas = abrir();
  await cargada();
  return { s, consultas };
}

test("RN-7: se llega desde el evento, agrega y muestra el total", async () => {
  const s = servidor();
  abrir("/admin/eventos/7");
  fireEvent.click(await screen.findByRole("link", { name: "Gastos" }));
  await cargada();
  expect(screen.getByText("Todavía no hay gastos.")).toBeDefined();
  expect(screen.getByText("Total de gastos: $0.00")).toBeDefined();

  llenar("Renta", " 5000 ");
  agregar();

  expect(await texto("Agregamos Renta: $5,000.00.")).toBeDefined();
  expect(s.enviado(0)).toMatchObject({ concepto: "Renta", monto: "5000" });
  expect(screen.getByText("Total de gastos: $5,000.00")).toBeDefined();
  expect(campo(alta(), "Concepto").value).toBe("");
  expect(campo(alta(), "Monto").value).toBe("");
  expect(campo(alta(), "Monto").getAttribute("inputmode")).toBe("decimal");
  await enfocado(() => campo(alta(), "Concepto"));
});

test("RN-7: el total es el del servidor, aunque pase del monto máximo", async () => {
  servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: { usuario: "ana", nombre: "Ana" } },
    "GET /api/admin/eventos/7/": { status: 200, cuerpo: EVENTO },
    [`GET ${RUTA}`]: { status: 200, cuerpo: { gastos: [], total: "199999999.98" } },
  });
  abrir();

  expect(await texto("Total de gastos: $199,999,999.98")).toBeDefined();
});

test("RN-7: cada gasto es una clave; la clave se repite tras fallar y cambia tras guardar", async () => {
  const s = servidor();
  s.fallas.push({ status: 502, guarda: true });
  abrir();
  await cargada();
  llenar("Renta", "5000");
  agregar();

  await screen.findByRole("alert");
  // La relectura ya muestra el gasto que sí se guardó.
  expect(await texto("Total de gastos: $5,000.00")).toBeDefined();
  expect(campo(alta(), "Concepto").value).toBe("Renta");
  agregar();
  await texto("Agregamos Renta: $5,000.00.");
  llenar("Sonido", "800");
  agregar();
  await texto("Agregamos Sonido: $800.00.");

  expect(s.enviado(1)).toEqual(s.enviado(0));
  expect(s.enviado(2).clave).not.toBe(s.enviado(0).clave);
  expect(s.todos).toHaveLength(2);
});

test("RN-7: un 400 marca cada campo, enfoca el primero y conserva la clave", async () => {
  const s = servidor();
  s.fallas.push({
    status: 400,
    cuerpo: {
      concepto: ["Escribe el concepto del gasto."],
      monto: ["El monto debe ser mayor que cero."],
    },
  });
  abrir();
  await cargada();
  agregar();

  expect(await texto("Escribe el concepto del gasto.")).toBeDefined();
  expect(screen.getByText("El monto debe ser mayor que cero.")).toBeDefined();
  expect(campo(alta(), "Monto").getAttribute("aria-invalid")).toBe("true");
  await enfocado(() => campo(alta(), "Concepto"));
  llenar("Renta", "1");
  agregar();
  await texto(/Agregamos Renta/);
  expect(s.enviado(1).clave).toBe(s.enviado(0).clave);
});

/** Un alta que sí se guardó pero cuya respuesta se perdió, reenviada con otro monto. */
async function registradaConOtrosDatos() {
  const s = servidor();
  s.fallas.push({ status: 502, guarda: true });
  abrir();
  await cargada();
  llenar("Renta", "5000");
  agregar();
  await screen.findByRole("alert");
  await waitFor(() => expect(boton("Agregar gasto").matches(":disabled")).toBe(false));
  llenar("Renta", "5500");
  agregar();
  await texto(/Este gasto ya se registró con otros datos/);
  return s;
}

test("RN-7: ya registrado con otros datos, lo muestra y no deja agregar hasta elegir", async () => {
  const s = await registradaConOtrosDatos();

  expect(screen.getByText("Guardado: Renta, $5,000.00.")).toBeDefined();
  expect(screen.getByText(/edítalo en la lista de abajo/)).toBeDefined();
  expect(boton("Agregar gasto").disabled).toBe(true);
  fireEvent.submit(screen.getByRole("form", { name: "Agregar gasto" }));
  expect(s.escrituras()).toHaveLength(2);
});

test("RN-7: «Conservar el registrado» limpia sin enviar nada", async () => {
  const s = await registradaConOtrosDatos();

  tocar("Conservar el registrado");

  expect(campo(alta(), "Concepto").value).toBe("");
  expect(campo(alta(), "Monto").value).toBe("");
  expect(screen.queryByText(/ya se registró con otros datos/)).toBeNull();
  expect(boton("Agregar gasto").disabled).toBe(false);
  expect(s.escrituras()).toHaveLength(2);
});

test("RN-7: «Agregar otro aparte» conserva lo escrito y usa una clave nueva", async () => {
  const s = await registradaConOtrosDatos();

  tocar("Agregar otro aparte");

  expect(campo(alta(), "Monto").value).toBe("5500");
  expect(s.escrituras()).toHaveLength(2);
  agregar();
  await texto("Agregamos Renta: $5,500.00.");
  expect(s.enviado(1).clave).toBe(s.enviado(0).clave);
  expect(s.enviado(2).clave).not.toBe(s.enviado(0).clave);
  expect(screen.getByText("Total de gastos: $10,500.00")).toBeDefined();
});

test("RN-7: si se anula el del aviso, el aviso lo dice", async () => {
  await registradaConOtrosDatos();

  tocar(/^Anular el gasto Renta,/);
  tocar("Sí, anular");

  expect(await texto(/Ese gasto está anulado\./)).toBeDefined();
  expect(screen.queryByText(/edítalo en la lista/)).toBeNull();
  // No hay nada que conservar: el botón lo dice.
  expect(screen.queryByRole("button", { name: "Conservar el registrado" })).toBeNull();
  tocar("Empezar otro gasto");
  expect(campo(alta(), "Monto").value).toBe("");
  expect(boton("Agregar gasto").disabled).toBe(false);
});

test("RN-7: un reintento que devuelve un gasto anulado no lo anuncia como agregado", async () => {
  const s = servidor();
  s.fallas.push({
    status: 200,
    cuerpo: { id: 9, concepto: "Renta", monto: "5000.00", anulado: true },
  });
  abrir();
  await cargada();
  llenar("Renta", "5000");
  agregar();

  expect(await texto(/ya se había anulado y no se agregó de nuevo/)).toBeDefined();
  expect(screen.queryByText(/Agregamos/)).toBeNull();
  expect(campo(alta(), "Concepto").value).toBe("Renta");
  await enfocado(() => campo(alta(), "Concepto"));
  agregar();
  await texto("Agregamos Renta: $5,000.00.");
  expect(s.enviado(1).clave).not.toBe(s.enviado(0).clave);
});

test("RN-7: se edita en la fila y cancelar no envía nada", async () => {
  const { s } = await conRenta();

  tocar(/^Editar el gasto Renta,/);
  expect(campo(fila("Renta"), "Concepto").value).toBe("Renta");
  expect(campo(fila("Renta"), "Monto").value).toBe("5000.00");
  await enfocado(() => campo(fila("Renta"), "Concepto"));
  poner(fila("Renta"), "Monto", "1");
  tocar("Cancelar");

  await enfocado(() => boton(/^Editar el gasto Renta,/));
  expect(s.escrituras()).toHaveLength(0);

  tocar(/^Editar el gasto Renta,/);
  expect(campo(fila("Renta"), "Monto").value).toBe("5000.00");
  poner(fila("Renta"), "Monto", "5500");
  tocar("Guardar");

  expect(await texto("Guardamos Renta: $5,500.00.")).toBeDefined();
  expect(s.escrituras()[0]?.cuerpo).toEqual({ monto: "5500" });
  expect(screen.getByText("Total de gastos: $5,500.00")).toBeDefined();
  await enfocado(() => boton(/^Editar el gasto Renta,/));
});

test("RN-7: solo manda lo tocado, para no revertir lo cambiado desde otro lado", async () => {
  const { s } = await conRenta();
  tocar(/^Editar el gasto Renta,/);
  // Otro dispositivo corrige el monto con la fila abierta.
  (s.todos[0] as Gasto).monto = "5500.00";
  poner(fila("Renta"), "Concepto", "Sala");
  tocar("Guardar");

  expect(await texto("Guardamos Sala: $5,500.00.")).toBeDefined();
  expect(s.escrituras()[0]?.cuerpo).toEqual({ concepto: "Sala" });
});

test("RN-7: tras una respuesta perdida, volver al valor anterior sí lo guarda", async () => {
  const { s } = await conRenta();
  s.fallas.push({ status: 502, guarda: true });
  tocar(/^Editar el gasto Renta,/);
  poner(fila("Renta"), "Monto", "5500");
  tocar("Guardar");
  await texto("Total de gastos: $5,500.00");
  await texto(/Algo salió mal/);

  poner(fila("Renta"), "Monto", "5000.00");
  tocar("Guardar");

  expect(await texto("Guardamos Renta: $5,000.00.")).toBeDefined();
  expect(s.escrituras()[1]?.cuerpo).toEqual({ monto: "5000.00" });
});

test("RN-7: un campo que se tocó y quedó igual no se envía", async () => {
  const { s } = await conRenta();
  tocar(/^Editar el gasto Renta,/);
  (s.todos[0] as Gasto).monto = "5500.00";
  poner(fila("Renta"), "Monto", "1");
  poner(fila("Renta"), "Monto", "5000.00");
  poner(fila("Renta"), "Concepto", "Sala");
  tocar("Guardar");

  expect(await texto("Guardamos Sala: $5,500.00.")).toBeDefined();
  expect(s.escrituras()[0]?.cuerpo).toEqual({ concepto: "Sala" });
});

test("RN-7: con una fila en edición las demás no se editan", async () => {
  const s = servidor();
  s.crear("Renta", "5000");
  s.crear("Sonido", "800");
  abrir();
  await cargada();

  tocar(/^Editar el gasto Renta,/);

  expect(boton(/^Editar el gasto Sonido,/).disabled).toBe(true);
});

test("RN-7: si editar falla, la fila sigue abierta con lo escrito y el error", async () => {
  const { s } = await conRenta();
  s.fallas.push({ status: 400, cuerpo: { monto: ["Usa como máximo dos decimales."] } });
  tocar(/^Editar el gasto Renta,/);
  poner(fila("Renta"), "Monto", "1.555");
  tocar("Guardar");

  expect(await texto("Usa como máximo dos decimales.")).toBeDefined();
  expect(campo(fila("Renta"), "Monto").value).toBe("1.555");
  await enfocado(() => campo(fila("Renta"), "Monto"));

  s.fallas.push({ status: 502 });
  tocar("Guardar");
  expect(await texto(/Algo salió mal/)).toBeDefined();
  expect(campo(fila("Renta"), "Monto").value).toBe("1.555");
});

test("una recarga de la lista no pisa lo que se está escribiendo", async () => {
  const { s, consultas } = await conRenta();
  tocar(/^Editar el gasto Renta,/);
  poner(fila("Renta"), "Concepto", "Renta de la sala");
  (s.todos[0] as Gasto).monto = "6000.00";

  await consultas.invalidateQueries();

  expect(await texto("Total de gastos: $6,000.00")).toBeDefined();
  expect(campo(fila("Renta"), "Concepto").value).toBe("Renta de la sala");
});

test("RN-7: si se anuló en otra pestaña mientras se editaba, queda el mensaje sin la fila", async () => {
  const { s, consultas } = await conRenta();
  tocar(/^Editar el gasto Renta,/);
  poner(fila("Renta"), "Monto", "1");
  (s.todos[0] as Gasto).anulado = true;
  // Aunque la lista se relea antes, la fila sigue hasta guardar.
  await consultas.invalidateQueries();
  await texto("Total de gastos: $0.00");

  tocar("Guardar");

  expect(await texto("Este gasto está anulado y ya no se puede editar.")).toBeDefined();
  expect(screen.queryByRole("button", { name: /^Editar el gasto Renta,/ })).toBeNull();
  expect(screen.queryByRole("form", { name: "Editar el gasto Renta" })).toBeNull();
  expect(screen.getByText("Todavía no hay gastos.")).toBeDefined();
  await enfocado(titulo);
});

test("cancelar una fila que ya salió de la lista la quita y pasa el foco al título", async () => {
  const { s, consultas } = await conRenta();
  tocar(/^Editar el gasto Renta,/);
  (s.todos[0] as Gasto).anulado = true;
  await consultas.invalidateQueries();
  await texto("Total de gastos: $0.00");

  tocar("Cancelar");

  expect(screen.getByText("Todavía no hay gastos.")).toBeDefined();
  await enfocado(titulo);
  expect(s.escrituras()).toHaveLength(0);
});

test.each(["editar", "anular"])("RN-1: un 404 al %s relee la lista y lo dice", async (accion) => {
  const { s } = await conRenta();
  s.fallas.push({ status: 404, cuerpo: { detail: "No encontrado." } });
  (s.todos[0] as Gasto).anulado = true;

  if (accion === "editar") {
    tocar(/^Editar el gasto Renta,/);
    tocar("Guardar");
  } else {
    tocar(/^Anular el gasto Renta,/);
    tocar("Sí, anular");
  }

  expect(await texto("No encontramos este gasto. Revisa la lista.")).toBeDefined();
  expect(await texto("Todavía no hay gastos.")).toBeDefined();
});

test("RNF-11: anular pide confirmación antes de llamar a la API", async () => {
  const { s } = await conRenta();

  tocar(/^Anular el gasto Renta,/);
  expect(
    screen.getByText("¿Anular el gasto Renta de $5,000.00? Dejará de sumar en el total."),
  ).toBeDefined();
  await enfocado(() => boton("No, conservar"));
  tocar("No, conservar");
  expect(screen.queryByText(/¿Anular el gasto/)).toBeNull();
  await enfocado(() => boton(/^Anular el gasto Renta,/));
  expect(s.escrituras()).toHaveLength(0);

  tocar(/^Anular el gasto Renta,/);
  expect(s.escrituras()).toHaveLength(0);
  tocar("Sí, anular");

  expect(await texto("Anulaste el gasto Renta.")).toBeDefined();
  expect(s.escrituras()).toHaveLength(1);
  expect(screen.getByText("Todavía no hay gastos.")).toBeDefined();
  expect(screen.getByText("Total de gastos: $0.00")).toBeDefined();
  await enfocado(titulo);
});

test("mientras se guarda no se puede agregar, editar ni anular", async () => {
  const { s } = await conRenta();
  const soltar = retener("POST", RUTA);
  llenar("Sonido", "800");
  agregar();

  await waitFor(() => expect(boton("Guardando…").matches(":disabled")).toBe(true));
  expect(campo(alta(), "Concepto").matches(":disabled")).toBe(true);
  expect(boton(/^Editar el gasto Renta,/).disabled).toBe(true);
  expect(boton(/^Anular el gasto Renta,/).disabled).toBe(true);
  soltar();
  await texto("Agregamos Sonido: $800.00.");
  expect(s.escrituras()).toHaveLength(1);
});

test("al volver con un guardado en curso espera antes de mostrar la lista", async () => {
  servidor();
  const soltar = retener("POST", RUTA);
  abrir();
  await cargada();
  llenar("Renta", "5000");
  agregar();
  await waitFor(() => expect(boton("Guardando…")).toBeDefined());

  fireEvent.click(screen.getByRole("link", { name: "Volver al evento" }));
  fireEvent.click(await screen.findByRole("link", { name: "Gastos" }));

  expect(await texto("Guardando tus cambios en los gastos…")).toBeDefined();
  soltar();
  await cargada();
});

test("al volver avisa de un guardado que falló sin verse", async () => {
  const s = servidor();
  s.fallas.push({ status: 502 });
  const soltar = retener("POST", RUTA);
  abrir();
  await cargada();
  llenar("Renta", "5000");
  agregar();
  await waitFor(() => expect(boton("Guardando…")).toBeDefined());
  fireEvent.click(screen.getByRole("link", { name: "Volver al evento" }));
  await screen.findByRole("link", { name: "Gastos" });
  soltar();
  await new Promise((resolver) => setTimeout(resolver));

  fireEvent.click(screen.getByRole("link", { name: "Gastos" }));

  expect(await texto(/No pudimos confirmar tus últimos cambios/)).toBeDefined();
});

test("dos gastos con el mismo concepto se distinguen por su monto", async () => {
  const s = servidor();
  s.crear("Sonido", "500");
  s.crear("Sonido", "900");
  abrir();
  await cargada();

  expect(boton("Editar el gasto Sonido, $500.00")).toBeDefined();
  expect(boton("Anular el gasto Sonido, $900.00")).toBeDefined();
});

/** Desde que se llama a `cortar`, las lecturas de la lista fallan hasta `volver`. */
function lecturaQueFalla() {
  const base = globalThis.fetch;
  let cortada = false;
  vi.stubGlobal("fetch", async (entrada: Request) => {
    if (cortada && entrada.method === "GET" && new URL(entrada.url).pathname === RUTA) {
      throw new TypeError("Failed to fetch");
    }
    return base(entrada);
  });
  return { cortar: () => (cortada = true), volver: () => (cortada = false) };
}

test("si la lista no se puede releer después de guardar, lo dice", async () => {
  servidor();
  const lectura = lecturaQueFalla();
  const consultas = abrir();
  await cargada();
  lectura.cortar();
  llenar("Renta", "5000");
  agregar();

  expect(await texto("Agregamos Renta: $5,000.00.")).toBeDefined();
  expect(await texto(/No pudimos actualizar la lista/)).toBeDefined();
  lectura.volver();
  await consultas.invalidateQueries();
  await waitFor(() => expect(screen.queryByText(/No pudimos actualizar la lista/)).toBeNull());
});

const SIN_CONEXION = "No hay conexión. Espera a que vuelva antes de agregar otro gasto.";

test("si se va la conexión antes de releer la lista, lo dice hasta que vuelve", async () => {
  const s = servidor();
  const soltar = retener("POST", RUTA);
  abrir();
  await cargada();
  llenar("Renta", "5000");
  agregar();
  await waitFor(() => expect(s.todos).toHaveLength(1));
  act(() => onlineManager.setOnline(false));
  soltar();

  expect(await texto(SIN_CONEXION)).toBeDefined();
  // Vuelve la red, pero la lista todavía no llega.
  const llegar = retener("GET", RUTA);
  const leidas = s.peticiones.length;
  act(() => onlineManager.setOnline(true));
  await waitFor(() => expect(s.peticiones.length).toBeGreaterThan(leidas));
  expect(screen.getByText(SIN_CONEXION)).toBeDefined();
  expect(screen.queryByText(/Recarga/)).toBeNull();
  llegar();

  await waitFor(() => expect(screen.queryByText(SIN_CONEXION)).toBeNull());
});

test("si la lectura ya había fallado y se va la conexión, deja de pedir recargar", async () => {
  servidor();
  const lectura = lecturaQueFalla();
  abrir();
  await cargada();
  lectura.cortar();
  llenar("Renta", "5000");
  agregar();
  await texto(/Recarga la página antes de agregar otro/);

  act(() => onlineManager.setOnline(false));
  expect(screen.getByText(SIN_CONEXION)).toBeDefined();
  expect(screen.queryByText(/Recarga/)).toBeNull();
  act(() => onlineManager.setOnline(true));

  expect(await texto(/Recarga la página antes de agregar otro/)).toBeDefined();
});

test("RN-7: el aviso no muestra como guardado un dato de una lista vieja", async () => {
  const s = servidor();
  s.crear("Renta", "5000");
  const lectura = lecturaQueFalla();
  abrir();
  await cargada();
  // Otro dispositivo lo corrigió y la lista no se ha podido releer.
  const gasto = { id: 1, concepto: "Renta", monto: "5500.00", anulado: false };
  const detail = "Este gasto ya se registró con otros datos.";
  s.fallas.push({ status: 409, cuerpo: { detail, gasto } });
  lectura.cortar();
  llenar("Renta", "5000");
  agregar();

  expect(await texto("Guardado: Renta, $5,500.00.")).toBeDefined();
  await texto(/No pudimos actualizar la lista/);
  expect(screen.getByText("Guardado: Renta, $5,500.00.")).toBeDefined();
});

test("si anular falla, el foco va al error", async () => {
  const { s } = await conRenta();
  s.fallas.push({ status: 502 });
  tocar(/^Anular el gasto Renta,/);
  tocar("Sí, anular");

  expect(await texto(/Algo salió mal/)).toBeDefined();
  await enfocado(titulo);
});

test("un evento que no existe", async () => {
  servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: { usuario: "ana", nombre: "Ana" } },
  });
  abrir();

  expect(await texto("No encontramos esta página")).toBeDefined();
});

// Issue #82: un guardado en pausa por falta de red.
const EN_ESPERA = "No hay conexión. Enviaremos tus cambios cuando vuelva; no cierres la página.";
const ESPERANDO = "Esperando conexión…";
const sinRed = () => act(() => onlineManager.setOnline(false));
const conRedDeNuevo = () => act(() => onlineManager.setOnline(true));

async function agregarSinRed() {
  const s = servidor();
  abrir();
  await cargada();
  llenar("Renta", "5000");
  sinRed();
  agregar();
  const aviso = await texto(EN_ESPERA);
  return { s, aviso };
}

test("RN-7: sin conexión, agregar avisa junto al botón y se envía una sola vez al volver", async () => {
  const { s, aviso } = await agregarSinRed();

  expect(aviso.getAttribute("role")).toBe("alert");
  await enfocado(() => aviso);
  expect(aviso.nextElementSibling).toBe(boton(ESPERANDO));
  expect(screen.queryByText("Guardando…")).toBeNull();
  expect(screen.queryByText(/Recarga/)).toBeNull();
  expect(s.escrituras()).toHaveLength(0);
  const llegar = retener("POST", RUTA);
  conRedDeNuevo();

  expect(await screen.findByRole("button", { name: "Guardando…" })).toBeDefined();
  expect(screen.queryByText(EN_ESPERA)).toBeNull();
  llegar();
  await texto("Agregamos Renta: $5,000.00.");
  expect(s.escrituras()).toHaveLength(1);
  expect(s.todos).toHaveLength(1);
});

test("sin conexión, editar avisa en su fila y se envía una sola vez al volver", async () => {
  const { s } = await conRenta();
  tocar(/^Editar el gasto Renta,/);
  poner(fila("Renta"), "Monto", "5500");
  sinRed();
  tocar("Guardar");

  const aviso = await texto(EN_ESPERA);
  expect(aviso.closest("form")).toBe(screen.getByRole("form", { name: "Editar el gasto Renta" }));
  expect(screen.getAllByText(EN_ESPERA)).toHaveLength(1);
  expect(fila("Renta").getByRole("button", { name: ESPERANDO })).toBeDefined();
  expect(s.escrituras()).toHaveLength(0);
  conRedDeNuevo();

  await texto("Guardamos Renta: $5,500.00.");
  expect(screen.queryByText(EN_ESPERA)).toBeNull();
  expect(s.escrituras()).toHaveLength(1);
});

test("sin conexión, anular avisa en su gasto y se envía una sola vez al volver", async () => {
  const { s } = await conRenta();
  sinRed();
  tocar(/^Anular el gasto Renta,/);
  tocar("Sí, anular");

  const aviso = await texto(EN_ESPERA);
  expect(aviso.closest("li")).toBe(boton(/^Anular el gasto Renta,/).closest("li"));
  expect(screen.getAllByText(EN_ESPERA)).toHaveLength(1);
  expect(s.escrituras()).toHaveLength(0);
  conRedDeNuevo();

  await texto("Anulaste el gasto Renta.");
  expect(screen.queryByText(EN_ESPERA)).toBeNull();
  expect(s.escrituras()).toHaveLength(1);
});

test("salir y volver con un gasto en pausa sigue avisando", async () => {
  const { s } = await agregarSinRed();

  fireEvent.click(screen.getByRole("link", { name: "Volver al evento" }));
  fireEvent.click(await screen.findByRole("link", { name: "Gastos" }));

  expect((await screen.findByRole("alert")).textContent).toBe(EN_ESPERA);
  expect(screen.queryByText("Guardando tus cambios en los gastos…")).toBeNull();
  expect(s.escrituras()).toHaveLength(0);
  conRedDeNuevo();

  await texto("Total de gastos: $5,000.00");
  expect(screen.queryByText(EN_ESPERA)).toBeNull();
  expect(s.escrituras()).toHaveLength(1);
});

test("con la lista sin actualizar, agregar sin conexión deja un solo aviso", async () => {
  servidor();
  const lectura = lecturaQueFalla();
  abrir();
  await cargada();
  lectura.cortar();
  llenar("Renta", "5000");
  agregar();
  await texto(/Recarga la página antes de agregar otro/);
  sinRed();
  llenar("Sonido", "800");
  agregar();

  await texto(EN_ESPERA);
  expect(screen.getAllByRole("alert")).toHaveLength(1);
  const llegar = retener("POST", RUTA);
  conRedDeNuevo();

  await screen.findByRole("button", { name: "Guardando…" });
  expect(screen.queryByText(/No hay conexión/)).toBeNull();
  llegar();
  await texto("Agregamos Sonido: $800.00.");
  expect(await texto(/Recarga la página antes de agregar otro/)).toBeDefined();
});

test("con conexión, el aviso de lista sin actualizar sigue mientras se guarda", async () => {
  servidor();
  const lectura = lecturaQueFalla();
  abrir();
  await cargada();
  lectura.cortar();
  llenar("Renta", "5000");
  agregar();
  await texto(/Recarga la página antes de agregar otro/);
  const llegar = retener("POST", RUTA);
  llenar("Sonido", "800");
  agregar();

  await screen.findByRole("button", { name: "Guardando…" });
  expect(screen.getByText(/Recarga la página antes de agregar otro/)).toBeDefined();
  llegar();
  await texto("Agregamos Sonido: $800.00.");
});
