import { onlineManager, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "../../App";
import { alExpirarSesion } from "../../api/cliente";
import type { components } from "../../api/esquema";
import { type Peticion, ponerCookieCsrf, retener, servidorFalso } from "../../pruebas/servidor";

// Issue #20: pantalla de ventas manuales (RN-26, RNF-4, RNF-11).
const RUTA = "/api/admin/eventos/7/ventas/";
const RUTA_LUGARES = "/api/admin/eventos/7/lugares/";

const EVENTO = {
  id: 7,
  nombre: "Función de prueba",
  estado: "publicado",
  precio_base: "150.00",
  inicio: null,
  cierre_apartados: null,
  apartados_abiertos: true,
  modalidad: "numerada",
};

type Lugar = components["schemas"]["Lugar"];
type Venta = components["schemas"]["Venta"];
type Pedido = components["schemas"]["RegistrarVenta"];

/** Un servidor con memoria, como el real: la clave repetida no vende dos veces. */
function servidor(modalidad: "numerada" | "general" | null = "numerada") {
  const lugares: Lugar[] = ["A1", "A2", "A3"].map((etiqueta, i) => ({
    id: i + 1,
    fila: 0,
    columna: i,
    etiqueta,
    precio: etiqueta === "A2" ? "200.00" : null,
    ocupado: false,
  }));
  const ventas: Venta[] = [];
  const porClave = new Map<string, { venta: Venta; pedido: string }>();
  /** Respuestas que se usan en lugar de la normal, en orden. `guarda`: la venta sí se registra. */
  const fallas: { status: number; cuerpo?: unknown; guarda?: boolean }[] = [];
  let ocupadosGenerales = 0;

  const sinClave = ({ clave: _, ...resto }: Pedido) => JSON.stringify(resto);

  function vender(pedido: Pedido): Venta {
    const elegidos = lugares.filter((x) => pedido.lugares?.includes(x.id));
    const cantidad = modalidad === "general" ? (pedido.cantidad ?? 0) : elegidos.length;
    const precios = modalidad === "general" ? Array(cantidad).fill("150.00") : [];
    const vendidos = elegidos.map((x) => ({
      id: x.id,
      etiqueta: x.etiqueta,
      precio: x.precio ?? "150.00",
    }));
    const suma = [...precios, ...vendidos.map((x) => x.precio)].reduce((a, x) => a + Number(x), 0);
    const id = porClave.size + 1;
    const venta: Venta = {
      id,
      tipo: pedido.tipo,
      estado: "pagado",
      referencia: `K7Q4R${id}`,
      nombre: pedido.nombre,
      telefono: pedido.telefono ?? null,
      cantidad,
      lugares: vendidos,
      total: (pedido.tipo === "cortesia" ? 0 : suma).toFixed(2),
      creado_en: "2027-03-01T18:00:00Z",
    };
    for (const lugar of elegidos) lugar.ocupado = true;
    ocupadosGenerales += modalidad === "general" ? cantidad : 0;
    ventas.unshift(venta);
    porClave.set(pedido.clave, { venta, pedido: sinClave(pedido) });
    return venta;
  }

  function registrar({ cuerpo }: Peticion) {
    const pedido = cuerpo as Pedido;
    const falla = fallas.shift();
    if (falla) {
      if (falla.guarda) vender(pedido);
      return falla;
    }
    const previa = porClave.get(pedido.clave);
    if (previa) {
      if (previa.pedido === sinClave(pedido)) return { status: 200, cuerpo: previa.venta };
      return {
        status: 409,
        cuerpo: {
          detail: "Esta venta ya se registró con otros datos. Revisa la lista de ventas.",
          lugares: [],
          venta: previa.venta,
        },
      };
    }
    return { status: 201, cuerpo: vender(pedido) };
  }

  function anular(venta: Venta) {
    venta.estado = "cancelado";
    ventas.splice(ventas.indexOf(venta), 1);
    for (const { id } of venta.lugares) {
      const lugar = lugares.find((x) => x.id === id);
      if (lugar) lugar.ocupado = false;
    }
    if (modalidad === "general") ocupadosGenerales -= venta.cantidad;
    return venta;
  }

  const estado = () => ({
    modalidad,
    modalidad_editable: ventas.length === 0,
    filas: modalidad === "numerada" ? 1 : null,
    columnas: modalidad === "numerada" ? 3 : null,
    cupo: modalidad === "general" ? 5 : null,
    ocupados: modalidad === "general" ? ocupadosGenerales : lugares.filter((x) => x.ocupado).length,
    lugares: modalidad === "numerada" ? lugares.map((x) => ({ ...x })) : [],
  });

  const { peticiones } = servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: { usuario: "ana", nombre: "Ana" } },
    "GET /api/admin/eventos/7/": { status: 200, cuerpo: EVENTO },
    [`GET ${RUTA_LUGARES}`]: () => ({ status: 200, cuerpo: estado() }),
    [`GET ${RUTA}`]: () => ({ status: 200, cuerpo: [...ventas] }),
    [`POST ${RUTA}`]: registrar,
    ...Object.fromEntries(
      [1, 2, 3].map((id) => [
        `POST ${RUTA}${id}/anular/`,
        () => ({ status: 200, cuerpo: anular(ventas.find((x) => x.id === id) as Venta) }),
      ]),
    ),
  });

  const enviados = () =>
    peticiones.filter((x) => x.metodo === "POST" && x.ruta === RUTA).map((x) => x.cuerpo as Pedido);
  const enviado = (n: number) => enviados()[n] as Pedido;
  const anulaciones = () => peticiones.filter((x) => x.ruta.endsWith("/anular/"));

  return { peticiones, enviados, enviado, anulaciones, lugares, ventas, fallas, vender };
}

afterEach(() => {
  vi.unstubAllGlobals();
  ponerCookieCsrf(null);
  alExpirarSesion(null);
  onlineManager.setOnline(true);
});

function abrir(ruta = "/admin/eventos/7/ventas") {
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

const campo = (nombre: string | RegExp) => screen.getByLabelText(nombre) as HTMLInputElement;
const poner = (nombre: string | RegExp, valor: string) =>
  fireEvent.change(campo(nombre), { target: { value: valor } });
const boton = (nombre: string | RegExp) =>
  screen.getByRole("button", { name: nombre }) as HTMLButtonElement;
const tocar = (nombre: string | RegExp) => fireEvent.click(boton(nombre));
const texto = (buscado: string | RegExp) => screen.findByText(buscado);
const registrar = () => tocar("Registrar venta");

async function cargada() {
  await screen.findByRole("button", { name: "Registrar venta" });
}

test("RN-26: se llega desde el evento y vende los lugares elegidos en la cuadrícula", async () => {
  const s = servidor();
  abrir("/admin/eventos/7");
  fireEvent.click(await screen.findByRole("link", { name: "Ventas manuales" }));
  await cargada();

  tocar("A1, libre");
  tocar(/^A2, libre/);
  expect(screen.getByText("Elegidos: A1, A2")).toBeDefined();
  poner("Nombre", "Luz Peña");
  poner("Teléfono (opcional)", "55 1234 5678");
  registrar();

  expect(await texto("Registramos la venta de Luz Peña: $350.00.")).toBeDefined();
  expect(s.enviado(0)).toMatchObject({
    tipo: "efectivo",
    nombre: "Luz Peña",
    telefono: "55 1234 5678",
    lugares: [1, 2],
  });
  expect(screen.getByText(/K7Q-4R1/)).toBeDefined();
  expect(boton(/^A1, ocupado/).disabled).toBe(true);
  expect(campo("Nombre").value).toBe("");
  expect(screen.queryByRole("alert")).toBeNull();
});

test("RN-26: en entrada general vende una cantidad, también de cortesía", async () => {
  const s = servidor("general");
  abrir();
  await cargada();
  expect(screen.getByText("Ocupados: 0 de 5")).toBeDefined();

  poner("Cantidad de lugares", "2");
  fireEvent.click(campo("Cortesía"));
  poner("Nombre", "Prensa");
  registrar();

  expect(await texto("Registramos la venta de Prensa: $0.00.")).toBeDefined();
  expect(s.enviado(0)).toMatchObject({ tipo: "cortesia", cantidad: 2, telefono: null });
  expect(screen.getByText("Ocupados: 2 de 5")).toBeDefined();
});

test("RN-26: sin lugares configurados no hay formulario y enlaza a configurarlos", async () => {
  servidor(null);
  abrir();

  expect(await screen.findByRole("link", { name: "Configura los lugares" })).toBeDefined();
  expect(screen.queryByRole("button", { name: "Registrar venta" })).toBeNull();
});

test("un 400 marca cada campo, enfoca el primero y conserva la clave", async () => {
  const s = servidor("general");
  s.fallas.push({
    status: 400,
    cuerpo: {
      cantidad: ["Escribe una cantidad de lugares, de 1 a 1,000."],
      nombre: ["Escribe el nombre de la persona."],
    },
  });
  abrir();
  await cargada();

  registrar();

  expect(await texto("Escribe el nombre de la persona.")).toBeDefined();
  expect(screen.getByText("Escribe una cantidad de lugares, de 1 a 1,000.")).toBeDefined();
  await waitFor(() => expect(document.activeElement).toBe(campo("Cantidad de lugares")));
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Luz");
  registrar();
  await texto(/Registramos la venta de Luz/);
  expect(s.enviado(1).clave).toBe(s.enviado(0).clave);
});

test("RN-14: si un lugar ya no está libre dice cuál, lo marca y refresca la cuadrícula", async () => {
  const s = servidor();
  abrir();
  await cargada();
  tocar("A1, libre");
  tocar(/^A2, libre/);
  poner("Nombre", "Luz");
  // Alguien más lo vende antes de que se envíe.
  (s.lugares[0] as Lugar).ocupado = true;
  s.fallas.push({
    status: 409,
    cuerpo: { detail: "Ya está ocupado: A1.", lugares: [1], venta: null },
  });

  registrar();

  expect(await texto("Ya está ocupado: A1.")).toBeDefined();
  await waitFor(() => expect(boton(/^A1, ocupado.*con error/).disabled).toBe(true));
  expect(screen.getByText("Elegidos: A2")).toBeDefined();
  expect(campo("Nombre").value).toBe("Luz");

  registrar();
  await texto("Registramos la venta de Luz: $200.00.");
  expect(s.enviado(1).clave).toBe(s.enviado(0).clave);
  expect(s.enviado(1).lugares).toEqual([2]);
});

test("sin respuesta clara conserva lo elegido y reintentar no vende dos veces", async () => {
  const s = servidor();
  s.fallas.push({ status: 502, guarda: true });
  abrir();
  await cargada();
  tocar("A1, libre");
  poner("Nombre", "Luz");
  registrar();

  await screen.findByRole("alert");
  // La relectura ya muestra la venta, y el lugar sigue elegido (y se podría soltar).
  await waitFor(() => expect(boton(/^A1, ocupado, elegido/).disabled).toBe(false));
  expect(screen.getByText("Elegidos: A1")).toBeDefined();
  registrar();

  expect(await texto("Registramos la venta de Luz: $150.00.")).toBeDefined();
  expect(s.enviado(1)).toEqual(s.enviado(0));
  expect(s.ventas).toHaveLength(1);
});

test("cada venta nueva lleva otra clave", async () => {
  const s = servidor("general");
  abrir();
  await cargada();

  for (const nombre of ["Luz", "Sol"]) {
    poner("Cantidad de lugares", "1");
    poner("Nombre", nombre);
    registrar();
    await texto(`Registramos la venta de ${nombre}: $150.00.`);
  }

  expect(s.enviado(1).clave).not.toBe(s.enviado(0).clave);
});

/** Una venta que sí se guardó pero cuya respuesta se perdió, reenviada con otra cantidad. */
async function registradaConOtrosDatos() {
  const s = servidor("general");
  s.fallas.push({ status: 502, guarda: true });
  abrir();
  await cargada();
  poner("Cantidad de lugares", "2");
  poner("Nombre", "Luz");
  registrar();
  await screen.findByRole("alert");
  await waitFor(() => expect(boton("Registrar venta").disabled).toBe(false));
  poner("Cantidad de lugares", "3");
  registrar();
  await texto(/Esta venta ya se registró con otros datos/);
  return s;
}

test("RN-26: ya registrada con otros datos, la muestra resaltada y no deja vender", async () => {
  const s = await registradaConOtrosDatos();

  expect(screen.getByText("Guardada: Luz, 2 lugares, $300.00.")).toBeDefined();
  expect(await texto("Ya registrada")).toBeDefined();
  expect(boton("Registrar venta").disabled).toBe(true);
  fireEvent.submit(campo("Nombre").closest("form") as HTMLFormElement);
  expect(s.enviados()).toHaveLength(2);
  expect(s.ventas).toHaveLength(1);
});

test("RN-26: «Conservar la registrada» limpia sin enviar nada", async () => {
  const s = await registradaConOtrosDatos();

  tocar("Conservar la registrada");

  expect(campo("Nombre").value).toBe("");
  expect(campo("Cantidad de lugares").value).toBe("");
  expect(screen.queryByText("Ya registrada")).toBeNull();
  expect(boton("Registrar venta").disabled).toBe(false);
  expect(s.enviados()).toHaveLength(2);
});

test("RN-26: solo «Registrar otra venta aparte» cambia la clave", async () => {
  const s = await registradaConOtrosDatos();

  tocar("Registrar otra venta aparte");

  expect(campo("Cantidad de lugares").value).toBe("3");
  expect(s.enviados()).toHaveLength(2);
  registrar();
  await texto("Registramos la venta de Luz: $450.00.");
  const [primera, segunda, tercera] = s.enviados() as [Pedido, Pedido, Pedido];
  expect(segunda.clave).toBe(primera.clave);
  expect(tercera.clave).not.toBe(primera.clave);
  expect(s.ventas).toHaveLength(2);
});

test("RN-26: si la registrada se anula, el aviso lo dice", async () => {
  await registradaConOtrosDatos();

  tocar(/^Anular la venta de Luz/);
  tocar("Sí, anular");

  expect(await texto(/Esa venta está anulada/)).toBeDefined();
});

test("RN-26: un reintento que devuelve una venta anulada no la anuncia como registrada", async () => {
  const s = servidor("general");
  abrir();
  await cargada();
  s.fallas.push({
    status: 200,
    cuerpo: {
      id: 9,
      tipo: "efectivo",
      estado: "cancelado",
      referencia: "K7Q4R9",
      nombre: "Luz",
      telefono: null,
      cantidad: 1,
      lugares: [],
      total: "150.00",
      creado_en: "2027-03-01T18:00:00Z",
    },
  });
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Luz");
  registrar();

  expect(await texto(/ya se había anulado/)).toBeDefined();
  expect(screen.queryByText(/Registramos la venta/)).toBeNull();
  expect(campo("Nombre").value).toBe("Luz");
});

test("RNF-11: anular pide confirmación antes de llamar a la API", async () => {
  const s = servidor();
  s.vender({ clave: "x", tipo: "efectivo", nombre: "Luz", telefono: "5512345678", lugares: [1] });
  abrir();
  await cargada();
  expect(boton(/^A1, ocupado/)).toBeDefined();

  tocar(/^Anular la venta de Luz/);
  expect(screen.getByText("¿Anular la venta de Luz? Sus lugares quedarán libres.")).toBeDefined();
  await waitFor(() => expect(document.activeElement).toBe(boton("No, conservar")));
  tocar("No, conservar");
  expect(screen.queryByText(/¿Anular la venta/)).toBeNull();
  expect(s.anulaciones()).toHaveLength(0);

  tocar(/^Anular la venta de Luz/);
  expect(s.anulaciones()).toHaveLength(0);
  tocar("Sí, anular");

  expect(await texto("Anulaste la venta de Luz.")).toBeDefined();
  expect(s.anulaciones()).toHaveLength(1);
  expect(screen.getByText("Todavía no hay ventas.")).toBeDefined();
  expect(boton("A1, libre").disabled).toBe(false);
});

test("mientras se guarda no se puede vender ni anular", async () => {
  const s = servidor("general");
  s.vender({ clave: "x", tipo: "efectivo", nombre: "Sol", telefono: null, cantidad: 1 });
  const soltar = retener("POST", RUTA);
  abrir();
  await cargada();
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Luz");
  registrar();

  await waitFor(() => expect(boton("Guardando…").matches(":disabled")).toBe(true));
  expect(campo("Nombre").matches(":disabled")).toBe(true);
  expect(boton(/^Anular la venta de Sol/).disabled).toBe(true);
  soltar();
  await texto(/Registramos la venta de Luz/);
});

test("al volver con la venta en curso espera antes de mostrar el formulario", async () => {
  servidor("general");
  const soltar = retener("POST", RUTA);
  abrir();
  await cargada();
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Luz");
  registrar();
  await waitFor(() => expect(boton("Guardando…")).toBeDefined());

  fireEvent.click(screen.getByRole("link", { name: "Volver al evento" }));
  fireEvent.click(await screen.findByRole("link", { name: "Ventas manuales" }));

  expect(await texto("Guardando la venta…")).toBeDefined();
  soltar();
  await cargada();
});

test("un evento que no existe y un error de carga", async () => {
  servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: { usuario: "ana", nombre: "Ana" } },
  });
  abrir();
  expect(await texto("No encontramos esta página")).toBeDefined();
});

test("un error de carga se muestra", async () => {
  servidorFalso({
    "GET /api/admin/sesion/": { status: 200, cuerpo: { usuario: "ana", nombre: "Ana" } },
    "GET /api/admin/eventos/7/": { status: 200, cuerpo: EVENTO },
    [`GET ${RUTA_LUGARES}`]: { status: 500 },
    [`GET ${RUTA}`]: { status: 200, cuerpo: [] },
  });
  abrir();

  expect((await screen.findByRole("alert")).textContent).toContain("Algo salió mal");
});

/** La siguiente petición a una ruta llega al servidor, pero la respuesta nunca vuelve. */
function cortarRed(fin: string) {
  const base = globalThis.fetch;
  let cortada = false;
  vi.stubGlobal("fetch", async (entrada: Request) => {
    const respuesta = await base(entrada);
    if (!cortada && entrada.method === "POST" && new URL(entrada.url).pathname.endsWith(fin)) {
      cortada = true;
      throw new TypeError("Failed to fetch");
    }
    return respuesta;
  });
}

test("sin conexión se puede reintentar con la misma clave", async () => {
  const s = servidor("general");
  cortarRed(RUTA);
  abrir();
  await cargada();
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Luz");
  registrar();

  expect(await texto(/No pudimos conectar/)).toBeDefined();
  await waitFor(() => expect(boton("Registrar venta").disabled).toBe(false));
  registrar();

  await texto("Registramos la venta de Luz: $150.00.");
  expect(s.enviado(1).clave).toBe(s.enviado(0).clave);
  expect(s.ventas).toHaveLength(1);
});

test("RNF-11: una confirmación abierta no anula mientras otra cosa se guarda", async () => {
  const s = servidor("general");
  s.vender({ clave: "x", tipo: "efectivo", nombre: "Sol", telefono: null, cantidad: 1 });
  const soltar = retener("POST", RUTA);
  abrir();
  await cargada();
  tocar(/^Anular la venta de Sol/);
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Luz");
  registrar();

  await waitFor(() => expect(boton("Sí, anular").disabled).toBe(true));
  soltar();
  await texto(/Registramos la venta de Luz/);
});

test("RN-26: si la registrada deja de estar en la lista, el aviso no dice que está abajo", async () => {
  await registradaConOtrosDatos();
  cortarRed("/anular/");

  tocar(/^Anular la venta de Luz/);
  tocar("Sí, anular");

  // La lista ya se leyó después del aviso: que no esté quiere decir que se anuló.
  expect(await texto(/Esa venta está anulada/)).toBeDefined();
  expect(screen.queryByText(/Está en la lista de abajo/)).toBeNull();
});

test("RN-26: registrar otra aparte suelta los lugares que ya son de la registrada", async () => {
  const s = servidor();
  s.fallas.push({ status: 502, guarda: true });
  abrir();
  await cargada();
  tocar("A1, libre");
  poner("Nombre", "Luz");
  registrar();
  await screen.findByRole("alert");
  await waitFor(() => expect(boton("Registrar venta").disabled).toBe(false));
  tocar(/^A2, libre/);
  registrar();
  await texto(/Esta venta ya se registró con otros datos/);

  tocar("Registrar otra venta aparte");

  expect(screen.getByText("Elegidos: A2")).toBeDefined();
});

test("RN-26: si la lista no se pudo leer, no da por anulada la registrada ni deja vender otra", async () => {
  const s = servidor("general");
  s.fallas.push({ status: 502, guarda: true });
  const base = globalThis.fetch;
  let sinLista = false;
  vi.stubGlobal("fetch", async (entrada: Request) => {
    if (sinLista && entrada.method === "GET" && new URL(entrada.url).pathname === RUTA) {
      throw new TypeError("Failed to fetch");
    }
    return base(entrada);
  });
  abrir();
  await cargada();
  sinLista = true;
  poner("Cantidad de lugares", "2");
  poner("Nombre", "Luz");
  registrar();
  await texto(/Algo salió mal/);
  await waitFor(() => expect(boton("Registrar venta").disabled).toBe(false));
  poner("Cantidad de lugares", "3");
  registrar();

  expect(await texto(/Todavía no aparece en la lista/)).toBeDefined();
  expect(screen.queryByText(/anulad/)).toBeNull();
  expect(screen.queryByRole("button", { name: "Registrar otra venta aparte" })).toBeNull();
  expect(boton("Registrar venta").disabled).toBe(true);

  sinLista = false;
  tocar("Actualizar la lista");

  expect(await texto("Ya registrada")).toBeDefined();
  expect(boton("Registrar otra venta aparte").disabled).toBe(false);
});

test("al anular se quita el error del último intento de venta", async () => {
  const s = servidor("general");
  s.vender({ clave: "x", tipo: "efectivo", nombre: "Sol", telefono: null, cantidad: 5 });
  s.fallas.push({
    status: 409,
    cuerpo: { detail: "Ya no quedan lugares libres.", lugares: [], venta: null },
  });
  abrir();
  await cargada();
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Luz");
  registrar();
  await texto("Ya no quedan lugares libres.");

  tocar(/^Anular la venta de Sol/);
  tocar("Sí, anular");

  await texto("Anulaste la venta de Sol.");
  expect(screen.queryByText("Ya no quedan lugares libres.")).toBeNull();
});

test("RN-14: si en la celda elegida ahora hay otro lugar, no queda elegido", async () => {
  const s = servidor();
  s.fallas.push({
    status: 400,
    cuerpo: { lugares: ["Un lugar que elegiste ya no existe. Recarga la página."] },
  });
  abrir();
  await cargada();
  tocar("A1, libre");
  poner("Nombre", "Luz");
  // En otro dispositivo se quitó y se creó otro en la misma celda.
  (s.lugares[0] as Lugar).id = 50;

  registrar();

  await texto(/ya no existe/);
  await waitFor(() => expect(boton("A1, libre").getAttribute("aria-pressed")).toBe("false"));
});

test("la clave se genera también sin contexto seguro (HTTP en la red local)", async () => {
  const s = servidor("general");
  const real = globalThis.crypto;
  vi.stubGlobal("crypto", { getRandomValues: real.getRandomValues.bind(real) });
  abrir();
  await cargada();
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Luz");
  registrar();

  await texto(/Registramos la venta de Luz/);
  expect(s.enviado(0).clave).toMatch(
    /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/,
  );
});

/** Desde que se llama a `cortar`, las lecturas de esas rutas fallan hasta `volver`. */
function lecturaQueFalla(...rutas: string[]) {
  const base = globalThis.fetch;
  let cortada = false;
  vi.stubGlobal("fetch", async (entrada: Request) => {
    if (cortada && entrada.method === "GET" && rutas.includes(new URL(entrada.url).pathname)) {
      throw new TypeError("Failed to fetch");
    }
    return base(entrada);
  });
  return { cortar: () => (cortada = true), volver: () => (cortada = false) };
}

const SIN_LISTA =
  "No pudimos actualizar la lista de ventas. Recarga la página antes de registrar otra.";
const SIN_LUGARES =
  "No pudimos actualizar los lugares. Recarga la página antes de registrar otra venta.";
const SIN_CONEXION = "No hay conexión. Espera a que vuelva antes de registrar otra venta.";

/** Vende un lugar en entrada general con esas lecturas cortadas. */
async function venderSinPoderLeer(...rutas: string[]) {
  servidor("general");
  const lectura = lecturaQueFalla(...rutas);
  const consultas = abrir();
  await cargada();
  lectura.cortar();
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Luz");
  registrar();
  expect(await texto("Registramos la venta de Luz: $150.00.")).toBeDefined();
  const releer = () => {
    lectura.volver();
    return act(() => consultas.invalidateQueries());
  };
  return { releer };
}

test("RN-26: si la lista no se puede releer después de vender, lo dice hasta que se lee", async () => {
  const { releer } = await venderSinPoderLeer(RUTA);

  const alerta = await screen.findByRole("alert");
  expect(alerta.textContent).toBe(SIN_LISTA);
  // Junto al botón: en el teléfono, lo que quede debajo puede no verse.
  expect(alerta.compareDocumentPosition(boton("Registrar venta"))).toBe(
    Node.DOCUMENT_POSITION_FOLLOWING,
  );
  expect(screen.getByText("Todavía no hay ventas.")).toBeDefined();
  await releer();

  await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
  expect(screen.getByText(/K7Q-4R1/)).toBeDefined();
});

test("si los lugares no se pueden releer después de vender, lo dice hasta que se leen", async () => {
  const { releer } = await venderSinPoderLeer(RUTA_LUGARES);

  expect((await screen.findByRole("alert")).textContent).toBe(SIN_LUGARES);
  expect(screen.getByText("Ocupados: 0 de 5")).toBeDefined();
  await releer();

  await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
  expect(screen.getByText("Ocupados: 1 de 5")).toBeDefined();
});

test("si no se pueden releer ni la lista ni los lugares, avisa una sola vez", async () => {
  await venderSinPoderLeer(RUTA, RUTA_LUGARES);

  expect((await screen.findByRole("alert")).textContent).toBe(SIN_LISTA);
  expect(screen.queryByText(SIN_LUGARES)).toBeNull();
});

test("RN-26: si se va la conexión antes de releer la lista, lo dice hasta que vuelve", async () => {
  const s = servidor("general");
  const soltar = retener("POST", RUTA);
  abrir();
  await cargada();
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Luz");
  registrar();
  await waitFor(() => expect(s.ventas).toHaveLength(1));
  act(() => onlineManager.setOnline(false));
  soltar();

  expect(await texto(SIN_CONEXION)).toBeDefined();
  // Vuelve la red, pero la lista todavía no llega.
  const llegar = retener("GET", RUTA);
  const leidas = s.peticiones.length;
  act(() => onlineManager.setOnline(true));
  await waitFor(() => expect(s.peticiones.length).toBeGreaterThan(leidas));
  expect(screen.getByText(SIN_CONEXION)).toBeDefined();
  llegar();

  await waitFor(() => expect(screen.queryByText(SIN_CONEXION)).toBeNull());
  expect(screen.getByText(/K7Q-4R1/)).toBeDefined();
});

test("salir y volver antes de que llegue la relectura no quita el aviso", async () => {
  const s = servidor("general");
  const soltar = retener("POST", RUTA);
  abrir();
  await cargada();
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Luz");
  registrar();
  await waitFor(() => expect(s.ventas).toHaveLength(1));
  act(() => onlineManager.setOnline(false));
  soltar();
  await texto(SIN_CONEXION);
  const llegar = retener("GET", RUTA);
  act(() => onlineManager.setOnline(true));

  fireEvent.click(screen.getByRole("link", { name: "Volver al evento" }));
  fireEvent.click(await screen.findByRole("link", { name: "Ventas manuales" }));
  await cargada();

  expect(screen.getByText("Todavía no hay ventas.")).toBeDefined();
  expect(screen.getByText(SIN_CONEXION)).toBeDefined();
  llegar();
  await waitFor(() => expect(screen.queryByText(SIN_CONEXION)).toBeNull());
  expect(screen.getByText(/K7Q-4R1/)).toBeDefined();
});

test("RN-26: con la venta sin respuesta no pide recargar, que perdería la clave", async () => {
  const s = servidor("general");
  s.fallas.push({ status: 502, guarda: true });
  const lectura = lecturaQueFalla(RUTA);
  abrir();
  await cargada();
  lectura.cortar();
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Luz");
  registrar();

  await texto(/Algo salió mal/);
  await waitFor(() => expect(boton("Registrar venta").disabled).toBe(false));
  expect(screen.queryByText(SIN_LISTA)).toBeNull();
  registrar();

  // La venta ya se confirmó con la misma clave: recargar ya no pierde nada.
  expect(await texto("Registramos la venta de Luz: $150.00.")).toBeDefined();
  expect(await texto(SIN_LISTA)).toBeDefined();
  expect(s.enviado(1).clave).toBe(s.enviado(0).clave);
  expect(s.ventas).toHaveLength(1);
});

/** Vende y se va la conexión antes de que la pantalla relea. */
async function venderYPerderLaConexion() {
  const s = servidor("general");
  const soltar = retener("POST", RUTA);
  abrir();
  await cargada();
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Luz");
  registrar();
  await waitFor(() => expect(s.ventas).toHaveLength(1));
  act(() => onlineManager.setOnline(false));
  soltar();
  await texto(SIN_CONEXION);
}

test("sin conexión no pide recargar, que perdería lo escrito", async () => {
  await venderYPerderLaConexion();
  poner("Nombre", "Sol");

  expect(screen.getByRole("alert").textContent).toBe(SIN_CONEXION);
  expect(screen.queryByText(/Recarga/)).toBeNull();
  expect(campo("Nombre").value).toBe("Sol");
});

test("si al volver la conexión la lista no se puede leer, pide recargar", async () => {
  await venderYPerderLaConexion();
  const lectura = lecturaQueFalla(RUTA);
  lectura.cortar();
  act(() => onlineManager.setOnline(true));

  expect(await texto(SIN_LISTA)).toBeDefined();
  expect(screen.queryByText(SIN_CONEXION)).toBeNull();
});

test("si la lectura ya había fallado y se va la conexión, deja de pedir recargar", async () => {
  await venderSinPoderLeer(RUTA);
  await texto(SIN_LISTA);

  act(() => onlineManager.setOnline(false));
  expect(screen.getByRole("alert").textContent).toBe(SIN_CONEXION);
  act(() => onlineManager.setOnline(true));

  expect(await texto(SIN_LISTA)).toBeDefined();
});

// Issue #82: un guardado en pausa por falta de red.
const EN_ESPERA = "No hay conexión. Enviaremos tus cambios cuando vuelva; no cierres la página.";
const ESPERANDO = "Esperando conexión…";
const sinRed = () => act(() => onlineManager.setOnline(false));
const conRedDeNuevo = () => act(() => onlineManager.setOnline(true));

/** Entrada general con una venta llenada, sin conexión y ya enviada. */
async function venderSinRed() {
  const s = servidor("general");
  abrir();
  await cargada();
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Luz");
  sinRed();
  registrar();
  const aviso = await texto(EN_ESPERA);
  return { s, aviso };
}

test("RN-26: sin conexión, vender avisa junto al botón y se envía una sola vez al volver", async () => {
  const { s, aviso } = await venderSinRed();

  expect(aviso.getAttribute("role")).toBe("alert");
  // Con la pantalla desplazada quedaría fuera: toma el foco.
  await waitFor(() => expect(document.activeElement).toBe(aviso));
  expect(aviso.nextElementSibling).toBe(boton(ESPERANDO));
  expect(boton(ESPERANDO).matches(":disabled")).toBe(true);
  expect(screen.queryByText("Guardando…")).toBeNull();
  expect(screen.queryByText(/Recarga/)).toBeNull();
  expect(s.enviados()).toHaveLength(0);
  const llegar = retener("POST", RUTA);
  conRedDeNuevo();

  expect(await screen.findByRole("button", { name: "Guardando…" })).toBeDefined();
  expect(screen.queryByText(EN_ESPERA)).toBeNull();
  llegar();
  await texto("Registramos la venta de Luz: $150.00.");
  expect(s.enviados()).toHaveLength(1);
  expect(s.ventas).toHaveLength(1);
});

test("sin conexión, anular avisa en su venta y se envía una sola vez al volver", async () => {
  const s = servidor("general");
  s.vender({ clave: "x", tipo: "efectivo", nombre: "Sol", telefono: null, cantidad: 1 });
  s.vender({ clave: "y", tipo: "efectivo", nombre: "Paz", telefono: null, cantidad: 1 });
  abrir();
  await cargada();
  sinRed();
  tocar(/^Anular la venta de Sol/);
  tocar("Sí, anular");

  const aviso = await texto(EN_ESPERA);
  expect(aviso.closest("li")).toBe(boton(/^Anular la venta de Sol/).closest("li"));
  expect(screen.getAllByText(EN_ESPERA)).toHaveLength(1);
  expect(s.anulaciones()).toHaveLength(0);
  conRedDeNuevo();

  await texto("Anulaste la venta de Sol.");
  expect(screen.queryByText(EN_ESPERA)).toBeNull();
  expect(s.anulaciones()).toHaveLength(1);
});

test("salir y volver con la venta en pausa sigue avisando", async () => {
  const { s } = await venderSinRed();

  fireEvent.click(screen.getByRole("link", { name: "Volver al evento" }));
  fireEvent.click(await screen.findByRole("link", { name: "Ventas manuales" }));

  expect((await screen.findByRole("alert")).textContent).toBe(EN_ESPERA);
  expect(screen.queryByText("Guardando la venta…")).toBeNull();
  expect(s.enviados()).toHaveLength(0);
  conRedDeNuevo();

  await texto(/K7Q-4R1/);
  expect(screen.queryByText(EN_ESPERA)).toBeNull();
  expect(s.enviados()).toHaveLength(1);
});

test("salir y volver con la anulación en pausa sigue avisando", async () => {
  const s = servidor("general");
  s.vender({ clave: "x", tipo: "efectivo", nombre: "Sol", telefono: null, cantidad: 1 });
  abrir();
  await cargada();
  sinRed();
  tocar(/^Anular la venta de Sol/);
  tocar("Sí, anular");
  await texto(EN_ESPERA);

  fireEvent.click(screen.getByRole("link", { name: "Volver al evento" }));
  fireEvent.click(await screen.findByRole("link", { name: "Ventas manuales" }));

  expect((await screen.findByRole("alert")).textContent).toBe(EN_ESPERA);
  expect(screen.queryByText("Anulando la venta…")).toBeNull();
  conRedDeNuevo();

  await texto("Todavía no hay ventas.");
  expect(s.anulaciones()).toHaveLength(1);
});

test("con la lista sin actualizar, vender sin conexión deja un solo aviso", async () => {
  await venderSinPoderLeer(RUTA);
  await texto(SIN_LISTA);
  sinRed();
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Sol");
  registrar();

  await texto(EN_ESPERA);
  expect(screen.getAllByRole("alert")).toHaveLength(1);
  const llegar = retener("POST", RUTA);
  conRedDeNuevo();

  // Con la red de vuelta y el envío en camino, nada dice que no hay conexión.
  await screen.findByRole("button", { name: "Guardando…" });
  expect(screen.queryByText(/No hay conexión/)).toBeNull();
  llegar();
  await texto("Registramos la venta de Sol: $150.00.");
  expect(await texto(SIN_LISTA)).toBeDefined();
});

test("con conexión, el aviso de lista sin actualizar sigue mientras se guarda", async () => {
  await venderSinPoderLeer(RUTA);
  await texto(SIN_LISTA);
  const llegar = retener("POST", RUTA);
  poner("Cantidad de lugares", "1");
  poner("Nombre", "Sol");
  registrar();

  await screen.findByRole("button", { name: "Guardando…" });
  expect(screen.getByRole("alert").textContent).toBe(SIN_LISTA);
  llegar();
  await texto("Registramos la venta de Sol: $150.00.");
});
