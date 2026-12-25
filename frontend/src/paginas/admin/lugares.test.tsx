import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "../../App";
import { alExpirarSesion } from "../../api/cliente";
import { type Peticion, ponerCookieCsrf, servidorFalso } from "../../pruebas/servidor";

// Issue #18: editor de cuadrícula y cupo (RN-8, RN-9, RN-10, RN-11, RNF-5).
const SESION = {
  "GET /api/admin/sesion/": { status: 200, cuerpo: { usuario: "ana", nombre: "Ana" } },
};
const RUTA = "/api/admin/eventos/7/lugares/";

type Lugar = {
  id: number;
  fila: number;
  columna: number;
  etiqueta: string;
  precio: string | null;
  ocupado: boolean;
};

const lugar = (id: number, columna: number, extra: Partial<Lugar> = {}): Lugar => ({
  id,
  fila: 0,
  columna,
  etiqueta: `A${columna + 1}`,
  precio: null,
  ocupado: false,
  ...extra,
});

function estado(extra: Record<string, unknown> = {}) {
  return {
    modalidad: null,
    modalidad_editable: true,
    filas: null,
    columnas: null,
    cupo: null,
    ocupados: 0,
    lugares: [],
    ...extra,
  };
}

const numerada = (lugares: Lugar[], columnas = lugares.length) =>
  estado({ modalidad: "numerada", filas: 1, columnas, lugares });
const general = (cupo: number) => estado({ modalidad: "general", cupo });

/** Responde al PUT como el servidor: los lugares nuevos vuelven con `id`. */
function guardar({ cuerpo }: Peticion) {
  const pedido = cuerpo as {
    modalidad: string;
    cupo?: number;
    filas?: number;
    columnas?: number;
    lugares?: Omit<Lugar, "ocupado">[];
  };
  if (pedido.modalidad === "general") {
    return { status: 200, cuerpo: general(pedido.cupo ?? 0) };
  }
  const lugares = (pedido.lugares ?? []).map((x, i) => ({
    ...x,
    id: x.id ?? 100 + i,
    ocupado: false,
  }));
  return { status: 200, cuerpo: estado({ ...pedido, lugares }) };
}

afterEach(() => {
  vi.unstubAllGlobals();
  ponerCookieCsrf(null);
  alExpirarSesion(null);
});

function abrir(ruta = "/admin/eventos/7/lugares") {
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

function servir(actual: unknown, alGuardar: Parameters<typeof servidorFalso>[0][string] = guardar) {
  return servidorFalso({
    ...SESION,
    [`GET ${RUTA}`]: { status: 200, cuerpo: actual },
    [`PUT ${RUTA}`]: alGuardar,
  });
}

const campo = (nombre: string | RegExp) => screen.getByLabelText(nombre) as HTMLInputElement;
const poner = (nombre: string, valor: string) =>
  fireEvent.change(campo(nombre), { target: { value: valor } });
const boton = (nombre: string | RegExp) =>
  screen.getByRole("button", { name: nombre }) as HTMLButtonElement;
const tocar = (nombre: string | RegExp) => fireEvent.click(boton(nombre));
const cuerpos = (peticiones: Peticion[]) =>
  peticiones.filter((x) => x.metodo === "PUT").map((x) => x.cuerpo);

async function cargada() {
  await screen.findByRole("radio", { name: "Lugares numerados" });
}

function aplicar(filas: string, columnas: string) {
  poner("Filas", filas);
  poner("Columnas", columnas);
  tocar("Aplicar tamaño");
}

test("RN-9: crea la cuadrícula, edita celdas y guarda; el segundo envío lleva los id", async () => {
  const { peticiones } = servir(estado());
  abrir();
  await cargada();
  expect(screen.queryByRole("button", { name: /Guardar/ })).toBeNull();

  fireEvent.click(campo("Lugares numerados"));
  aplicar("1", "3");
  tocar("A1, libre");
  poner("Etiqueta", "Palco");
  poner("Precio (opcional)", "200");
  tocar(/^A2,/);
  fireEvent.click(campo("Es pasillo"));
  tocar("Guardar");

  expect(await screen.findByText("Guardamos los lugares.")).toBeDefined();
  expect(cuerpos(peticiones)[0]).toEqual({
    modalidad: "numerada",
    filas: 1,
    columnas: 3,
    lugares: [
      { fila: 0, columna: 0, etiqueta: "Palco", precio: "200" },
      { fila: 0, columna: 2, etiqueta: "A3", precio: null },
    ],
  });

  tocar("Guardar");
  await waitFor(() => expect(cuerpos(peticiones)).toHaveLength(2));
  expect(cuerpos(peticiones)[1]).toMatchObject({ lugares: [{ id: 100 }, { id: 101 }] });
});

test("RN-9: un 400 por lugar marca la celda, la elige y enfoca su campo", async () => {
  servir(numerada([lugar(1, 0), lugar(2, 1)]), {
    status: 400,
    cuerpo: { lugares: [{}, { etiqueta: ["Esta etiqueta se repite."] }] },
  });
  abrir();
  await cargada();

  tocar("Guardar");

  expect(await screen.findByText("Esta etiqueta se repite.")).toBeDefined();
  expect(boton(/^A2, libre, elegido, con error/)).toBeDefined();
  await waitFor(() => expect(document.activeElement).toBe(campo("Etiqueta")));
  expect(screen.getByText("Revisa los lugares marcados.")).toBeDefined();
});

test("un tamaño que no cabe se explica y el que no se ha aplicado no se guarda", async () => {
  servir(numerada([lugar(1, 0)]));
  abrir();
  await cargada();

  poner("Columnas", "51");
  expect(boton("Guardar").disabled).toBe(true);
  tocar("Aplicar tamaño");
  expect(screen.getByText("Escribe un número entero de columnas, de 1 a 50.")).toBeDefined();
});

test("RN-10: guarda el cupo y muestra su error junto al campo", async () => {
  let intentos = 0;
  const { peticiones } = servir(estado(), (peticion) => {
    intentos += 1;
    return intentos === 1
      ? { status: 400, cuerpo: { cupo: ["Escribe un número entero de lugares, de 1 a 1,000."] } }
      : guardar(peticion);
  });
  abrir();
  await cargada();

  fireEvent.click(campo("Entrada general"));
  poner("Cupo (lugares)", "0");
  tocar("Guardar");
  expect(
    await screen.findByText("Escribe un número entero de lugares, de 1 a 1,000."),
  ).toBeDefined();
  expect(campo("Cupo (lugares)").getAttribute("aria-invalid")).toBe("true");

  poner("Cupo (lugares)", "80");
  tocar("Guardar");
  expect(await screen.findByText("Guardamos los lugares.")).toBeDefined();
  expect(cuerpos(peticiones)[1]).toEqual({ modalidad: "general", cupo: 80 });
});

test("RN-8 y RN-11: modalidad fija y lugar ocupado bloqueados; su precio sí cambia", async () => {
  servir(
    { ...numerada([lugar(1, 0, { ocupado: true }), lugar(2, 1)]), modalidad_editable: false },
    {
      status: 400,
      cuerpo: { lugares_quitados: ["No puedes quitar lugares ocupados: A1."] },
    },
  );
  abrir();
  await cargada();

  expect(campo("Entrada general").closest("fieldset")?.disabled).toBe(true);
  tocar("A1, ocupado");
  expect(campo("Etiqueta").disabled).toBe(true);
  expect(campo("Es pasillo").disabled).toBe(true);
  expect(campo("Precio (opcional)").disabled).toBe(false);

  aplicar("1", "1");
  tocar(/^Guardar/);
  expect(await screen.findByText("No puedes quitar lugares ocupados: A1.")).toBeDefined();
});

test("avisa cuántos lugares se quitarán al reducir y marcar pasillo, sin pedir confirmación", async () => {
  const { peticiones } = servir(numerada([lugar(1, 0), lugar(2, 1), lugar(3, 2)]));
  abrir();
  await cargada();

  aplicar("1", "2");
  expect(screen.getByText("Al guardar se quitará 1 lugar.")).toBeDefined();
  expect(boton("Guardar y quitar 1 lugar")).toBeDefined();
  tocar(/^A2,/);
  fireEvent.click(campo("Es pasillo"));
  expect(screen.getByText("Al guardar se quitarán 2 lugares.")).toBeDefined();
  tocar("Guardar y quitar 2 lugares");

  expect(await screen.findByText("Guardamos los lugares.")).toBeDefined();
  expect(cuerpos(peticiones)).toHaveLength(1);
  expect(screen.queryByText(/Al guardar se quitar/)).toBeNull();
});

test("avisa al pasar de cuadrícula a cupo y, al regresar, conserva los id", async () => {
  const { peticiones } = servir(numerada([lugar(1, 0), lugar(2, 1)]));
  abrir();
  await cargada();

  fireEvent.click(campo("Entrada general"));
  expect(
    screen.getByText(
      "Al guardar se quitarán los 2 lugares de la cuadrícula, con sus etiquetas y precios.",
    ),
  ).toBeDefined();
  expect(boton("Guardar y quitar 2 lugares")).toBeDefined();

  fireEvent.click(campo("Lugares numerados"));
  expect(screen.queryByText(/Al guardar se quitar/)).toBeNull();
  tocar("Guardar");
  await screen.findByText("Guardamos los lugares.");
  expect(cuerpos(peticiones)[0]).toMatchObject({ lugares: [{ id: 1 }, { id: 2 }] });
});

test("avisa al pasar de cupo a cuadrícula", async () => {
  servir(general(1));
  abrir();
  await cargada();

  fireEvent.click(campo("Lugares numerados"));
  expect(screen.getByText("Al guardar se quitará el cupo de 1 lugar.")).toBeDefined();
  expect(boton("Guardar y quitar 1 lugar")).toBeDefined();
});

test("un evento ajeno o inexistente no se encuentra", async () => {
  servidorFalso(SESION);
  abrir();

  expect(await screen.findByRole("heading", { name: "No encontramos esta página" })).toBeDefined();
});

test("si la carga falla muestra el mensaje", async () => {
  servidorFalso({ ...SESION, [`GET ${RUTA}`]: { status: 500, cuerpo: "boom" } });
  abrir();

  expect((await screen.findByRole("alert")).textContent).toBe(
    "Algo salió mal de nuestro lado. Inténtalo de nuevo en un momento.",
  );
});

test("mientras guarda no se puede editar, y la respuesta trae los id", async () => {
  const { peticiones } = servir(numerada([lugar(1, 0)]));
  const falso = globalThis.fetch;
  let soltar = () => {};
  const espera = new Promise<void>((resolver) => {
    soltar = resolver;
  });
  vi.stubGlobal("fetch", async (peticion: Request) => {
    if (peticion.method === "PUT") await espera;
    return falso(peticion);
  });
  abrir();
  await cargada();
  tocar(/^A1,/);

  tocar("Guardar");
  await screen.findByRole("button", { name: "Guardando…" });
  for (const control of [
    campo("Entrada general"),
    campo("Columnas"),
    boton("Aplicar tamaño"),
    boton(/^A1,/),
    campo("Etiqueta"),
    campo("Precio (opcional)"),
  ]) {
    expect(control.matches(":disabled")).toBe(true);
  }

  soltar();
  expect(await screen.findByText("Guardamos los lugares.")).toBeDefined();
  expect(campo("Etiqueta").matches(":disabled")).toBe(false);
  expect(cuerpos(peticiones)).toHaveLength(1);
});
