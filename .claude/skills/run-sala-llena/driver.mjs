// Maneja la app en un navegador sin ventana (Edge o Chrome) por el protocolo DevTools.
// Sin dependencias: usa el WebSocket y el fetch que trae Node.
// Lee un comando por línea de la entrada estándar; termina con código 1 al primer fallo.
//
//   viewport <ancho> [alto]     tamaño de pantalla (por defecto 360 x 800)
//   nav <ruta|url>              abre una página (rutas relativas a APP_URL)
//   wait <texto>                espera hasta que el texto sea visible
//   fill <selector> | <valor>   escribe en un campo
//   click <selector>            hace clic en un elemento
//   text [selector]             imprime el texto visible
//   eval <js>                   evalúa una expresión e imprime el resultado
//   noscroll                    falla si la página se desplaza en horizontal (RNF-4)
//   ss <nombre>                 guarda <SHOTS>/<nombre>.png
//   errors                      falla si hubo excepciones o errores de consola
//   retener <método> <ruta>     retiene las respuestas de ese método y ruta (* vale un segmento)
//   soltar <método> <ruta>      espera una respuesta retenida, la entrega y deja de retener
//   soltar <método> <ruta> perdida   igual, pero la página recibe un 502
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { createInterface } from "node:readline";
import { setTimeout as pausa } from "node:timers/promises";

const APP_URL = process.env.APP_URL ?? "http://localhost:5173";
const SHOTS = resolve(process.env.SHOTS ?? join(tmpdir(), "sala-llena-shots"));
const NAVEGADORES = [
  process.env.BROWSER_BIN,
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
];

const ejecutable = NAVEGADORES.find((r) => r && existsSync(r));
if (!ejecutable) {
  console.error("No encontré Edge ni Chrome; define BROWSER_BIN con la ruta del ejecutable.");
  process.exit(1);
}

const perfil = mkdtempSync(join(tmpdir(), "sala-llena-perfil-"));
const navegador = spawn(
  ejecutable,
  [
    "--headless=new",
    "--remote-debugging-port=0",
    `--user-data-dir=${perfil}`,
    "--no-first-run",
    "--no-default-browser-check",
    "about:blank",
  ],
  { stdio: "ignore" },
);

async function hasta(descripcion, intento, ms = 15000) {
  const limite = Date.now() + ms;
  while (Date.now() < limite) {
    try {
      const valor = await intento();
      if (valor) return valor;
    } catch {
      // todavía no está listo
    }
    await pausa(100);
  }
  throw new Error(`Se agotó el tiempo esperando ${descripcion}`);
}

let socket;
let siguiente = 0;
const pendientes = new Map();
const errores = [];
/** Lo que se está reteniendo: «MÉTODO ruta» → patrón y peticiones en pausa. */
const retenciones = new Map();

function cdp(method, params = {}) {
  const id = ++siguiente;
  socket.send(JSON.stringify({ id, method, params }));
  // Sin límite, una llamada sin respuesta deja el driver colgado para siempre.
  return new Promise((ok, mal) => {
    const reloj = setTimeout(() => {
      pendientes.delete(id);
      mal(new Error(`El navegador no respondió a ${method} en 30 s`));
    }, 30000);
    pendientes.set(id, {
      ok: (r) => {
        clearTimeout(reloj);
        ok(r);
      },
      mal: (e) => {
        clearTimeout(reloj);
        mal(e);
      },
    });
  });
}

function alPausar({ requestId, request, resourceType }) {
  const { pathname } = new URL(request.url);
  // La página misma nunca se retiene: `nav` no volvería y no habría forma de soltarla.
  const pagina = resourceType === "Document";
  for (const { metodo, patron, retenidas } of retenciones.values()) {
    if (!pagina && request.method === metodo && patron.test(pathname)) {
      retenidas.push(requestId);
      return;
    }
  }
  // Falla si la página ya canceló la petición; no hay nada que entregar.
  cdp("Fetch.continueRequest", { requestId }).catch(() => {});
}

function leerRetencion(resto) {
  const [metodo = "", ruta = "", ...sobran] = resto.split(/\s+/);
  if (!metodo || !ruta.startsWith("/")) throw new Error("Falta el método o la ruta (empieza con /)");
  return { metodo: metodo.toUpperCase(), ruta, sobran };
}

/** Si alguna petición podría coincidir con las dos rutas. */
function seTraslapan(una, otra) {
  const [a, b] = [una.split("/"), otra.split("/")];
  return a.length === b.length && a.every((s, i) => s === b[i] || `${s}${b[i]}`.includes("*"));
}

async function conectar() {
  const puerto = await hasta("el puerto del navegador", () =>
    readFileSync(join(perfil, "DevToolsActivePort"), "utf8").split("\n")[0],
  );
  const pagina = await hasta("la pestaña", async () => {
    const lista = await (await fetch(`http://127.0.0.1:${puerto}/json/list`)).json();
    return lista.find((t) => t.type === "page");
  });
  socket = new WebSocket(pagina.webSocketDebuggerUrl);
  await new Promise((ok, mal) => {
    socket.onopen = ok;
    socket.onerror = mal;
  });
  socket.onmessage = ({ data }) => {
    const m = JSON.parse(data);
    if (m.id) {
      const p = pendientes.get(m.id);
      if (!p) return;
      pendientes.delete(m.id);
      if (m.error) p.mal(new Error(m.error.message));
      else p.ok(m.result);
    } else if (m.method === "Fetch.requestPaused") {
      alPausar(m.params);
    } else if (m.method === "Page.frameNavigated" && !m.params.frame.parentId) {
      // La página que pidió lo retenido ya no existe: soltarlo no le llegaría a nadie.
      for (const retencion of retenciones.values()) retencion.retenidas.length = 0;
    } else if (m.method === "Runtime.exceptionThrown") {
      errores.push(m.params.exceptionDetails.exception?.description ?? "excepción");
    } else if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") {
      errores.push(m.params.args.map((a) => a.value ?? a.description).join(" "));
    }
  };
  await cdp("Page.enable");
  await cdp("Runtime.enable");
}

async function evaluar(expresion) {
  const r = await cdp("Runtime.evaluate", {
    expression: expresion,
    returnByValue: true,
    awaitPromise: true,
  });
  if (r.exceptionDetails) {
    throw new Error(r.exceptionDetails.exception?.description ?? r.exceptionDetails.text);
  }
  return r.result.value;
}

const viewport = (ancho, alto) =>
  cdp("Emulation.setDeviceMetricsOverride", {
    width: ancho,
    height: alto,
    deviceScaleFactor: 1,
    mobile: ancho < 768,
  });

const elemento = (selector) =>
  hasta(`el elemento ${selector}`, () =>
    evaluar(`Boolean(document.querySelector(${JSON.stringify(selector)}))`),
  );

const comandos = {
  async viewport(resto) {
    const [ancho, alto = 800] = resto.split(/\s+/).map(Number);
    await viewport(ancho, alto);
  },
  async nav(resto) {
    const url = new URL(resto || "/", APP_URL).href;
    const r = await cdp("Page.navigate", { url });
    if (r.errorText) throw new Error(`${url}: ${r.errorText}`);
    await hasta("la carga de la página", () => evaluar("document.readyState === 'complete'"));
  },
  async wait(texto) {
    await hasta(`el texto «${texto}»`, () =>
      evaluar(`document.body.innerText.includes(${JSON.stringify(texto)})`),
    );
  },
  async fill(resto) {
    const [selector, valor = ""] = resto.split(" | ");
    await elemento(selector);
    // React solo registra el cambio si se usa el setter nativo y se emite "input".
    await evaluar(`(() => {
      const el = document.querySelector(${JSON.stringify(selector)});
      const set = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el), "value").set;
      el.focus();
      set.call(el, ${JSON.stringify(valor)});
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
    })()`);
  },
  async click(selector) {
    await elemento(selector);
    await evaluar(`document.querySelector(${JSON.stringify(selector)}).click()`);
  },
  async text(selector) {
    const s = selector || "body";
    await elemento(s);
    console.log(await evaluar(`document.querySelector(${JSON.stringify(s)}).innerText`));
  },
  async eval(js) {
    console.log(JSON.stringify(await evaluar(js)));
  },
  async noscroll() {
    const m = await evaluar(
      "({ contenido: document.documentElement.scrollWidth, pantalla: document.documentElement.clientWidth })",
    );
    console.log(`ancho del contenido ${m.contenido}px, pantalla ${m.pantalla}px`);
    if (m.contenido > m.pantalla) throw new Error("La página se desplaza en horizontal (RNF-4)");
  },
  async ss(nombre) {
    const { data } = await cdp("Page.captureScreenshot", { format: "png" });
    mkdirSync(SHOTS, { recursive: true });
    const ruta = join(SHOTS, `${nombre || "pantalla"}.png`);
    writeFileSync(ruta, Buffer.from(data, "base64"));
    console.log(`captura: ${ruta}`);
  },
  async errors() {
    if (errores.length) throw new Error(`Errores en la página:\n${errores.join("\n")}`);
    console.log("sin errores de consola");
  },
  async retener(resto) {
    const { metodo, ruta, sobran } = leerRetencion(resto);
    if (sobran.length) throw new Error(`Sobra: ${sobran.join(" ")}`);
    if (/[?#]/.test(ruta)) throw new Error("La ruta va sin consulta (?) ni fragmento (#)");
    // Cada respuesta se guarda en una sola retención: con dos, `soltar` esperaría en la otra.
    for (const otra of retenciones.values()) {
      if (otra.metodo === metodo && seTraslapan(otra.ruta, ruta)) {
        throw new Error(`Ya se está reteniendo ${metodo} ${otra.ruta}`);
      }
    }
    const patron = new RegExp(
      `^${ruta
        .split("*")
        .map((parte) => parte.replace(/[.+?^${}()|[\]\\]/g, "\\$&"))
        .join("[^/]+")}$`,
    );
    // En la etapa de respuesta el servidor ya procesó la petición. Activarlo otra vez no estorba.
    await cdp("Fetch.enable", { patterns: [{ urlPattern: "*", requestStage: "Response" }] });
    retenciones.set(`${metodo} ${ruta}`, { metodo, ruta, patron, retenidas: [] });
  },
  async soltar(resto) {
    const { metodo, ruta, sobran } = leerRetencion(resto);
    const [modo, ...mas] = sobran;
    if (mas.length || (modo && modo !== "perdida")) throw new Error(`Sobra: ${sobran.join(" ")}`);
    const clave = `${metodo} ${ruta}`;
    const retencion = retenciones.get(clave);
    if (!retencion) throw new Error(`No se está reteniendo ${clave}`);
    const { retenidas } = retencion;
    await hasta(`una respuesta retenida de ${clave}`, () => retenidas.length > 0);
    retenciones.delete(clave);
    for (const requestId of retenidas) {
      if (modo) await cdp("Fetch.fulfillRequest", { requestId, responseCode: 502 });
      else await cdp("Fetch.continueRequest", { requestId });
    }
    console.log(`${modo ? "perdidas" : "entregadas"}: ${retenidas.length}`);
  },
};

let codigo = 0;
try {
  // Las líneas se leen completas antes de abrir el navegador para no perder ninguna.
  const lineas = [];
  for await (const linea of createInterface({ input: process.stdin })) lineas.push(linea.trim());
  await conectar();
  await viewport(360, 800);
  for (const linea of lineas) {
    if (!linea || linea.startsWith("#")) continue;
    const [nombre, ...partes] = linea.split(" ");
    console.log(`> ${linea}`);
    if (!comandos[nombre]) throw new Error(`Comando desconocido: ${nombre}`);
    await comandos[nombre](partes.join(" ").trim());
  }
} catch (error) {
  console.error(`FALLA: ${error.message}`);
  codigo = 1;
} finally {
  if (socket?.readyState === WebSocket.OPEN) {
    cdp("Browser.close").catch(() => {});
  } else {
    navegador.kill();
  }
  await Promise.race([new Promise((ok) => navegador.once("exit", ok)), pausa(5000)]);
  try {
    rmSync(perfil, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
  } catch {
    // Windows puede tardar en soltar el perfil temporal; no es un fallo de la app.
  }
}
process.exit(codigo);
