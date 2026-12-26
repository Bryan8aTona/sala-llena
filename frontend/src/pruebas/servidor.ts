import { vi } from "vitest";

export type Peticion = { metodo: string; ruta: string; csrf: string | null; cuerpo: unknown };
type Respuesta = { status: number; cuerpo?: unknown };
type Manejador = Respuesta | ((peticion: Peticion) => Respuesta);

/** Servidor falso: responde por «MÉTODO /ruta» y registra cada petición recibida. */
export function servidorFalso(rutas: Record<string, Manejador>) {
  const peticiones: Peticion[] = [];
  const fetchFalso = vi.fn(async (entrada: Request) => {
    const url = new URL(entrada.url);
    const texto = await entrada.clone().text();
    const peticion: Peticion = {
      metodo: entrada.method,
      ruta: url.pathname,
      csrf: entrada.headers.get("X-CSRFToken"),
      cuerpo: texto ? JSON.parse(texto) : null,
    };
    peticiones.push(peticion);
    const manejador = rutas[`${peticion.metodo} ${peticion.ruta}`];
    if (!manejador) {
      return new Response(JSON.stringify({ detail: "No encontrado." }), { status: 404 });
    }
    const { status, cuerpo } = typeof manejador === "function" ? manejador(peticion) : manejador;
    return new Response(cuerpo === undefined ? null : JSON.stringify(cuerpo), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fetchFalso);
  return { peticiones };
}

export function ponerCookieCsrf(valor: string | null) {
  // biome-ignore lint/suspicious/noDocumentCookie: jsdom no trae la Cookie Store API.
  document.cookie = valor
    ? `csrftoken=${valor}; path=/`
    : "csrftoken=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT";
}

/** Retiene las respuestas de un método para ver la pantalla a medio camino. Cada petición llega al
 * servidor falso al enviarse; lo que espera es su respuesta. Se llama después de `servidorFalso`.
 * Con `ruta`, solo retiene las de esa ruta. */
export function retener(metodo: string, ruta?: string) {
  const base = globalThis.fetch;
  let soltar: () => void = () => {};
  const puerta = new Promise<void>((resolver) => {
    soltar = resolver;
  });
  vi.stubGlobal("fetch", async (entrada: Request) => {
    const respuesta = await base(entrada);
    if (entrada.method === metodo && (!ruta || new URL(entrada.url).pathname === ruta)) {
      await puerta;
    }
    return respuesta;
  });
  return () => soltar();
}
