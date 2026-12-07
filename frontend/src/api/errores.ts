/** Error de la API con un mensaje ya listo para mostrar al usuario (RNF-10). */
export class ErrorApi extends Error {
  readonly status: number;

  constructor(status: number, mensaje: string) {
    super(mensaje);
    this.name = "ErrorApi";
    this.status = status;
  }
}

const MENSAJE_GENERICO = "Algo salió mal de nuestro lado. Inténtalo de nuevo en un momento.";
const MENSAJE_RED = "No pudimos conectar. Revisa tu conexión e inténtalo de nuevo.";

// Los errores por campo de DRF vienen en el idioma del servidor; aquí se reescriben en español.
const MENSAJES_POR_CAMPO: Record<string, string> = {
  usuario: "Escribe tu usuario.",
  contrasena: "Escribe tu contraseña.",
};

function esObjeto(valor: unknown): valor is Record<string, unknown> {
  return typeof valor === "object" && valor !== null;
}

/** Convierte el cuerpo de un error del servidor en un mensaje en español de México. */
export function mensajeDeError(status: number, cuerpo: unknown): string {
  if (status >= 500 || !esObjeto(cuerpo)) {
    return MENSAJE_GENERICO;
  }
  if (typeof cuerpo.detail === "string" && cuerpo.detail) {
    return cuerpo.detail;
  }
  for (const [campo, mensaje] of Object.entries(MENSAJES_POR_CAMPO)) {
    if (campo in cuerpo) {
      return mensaje;
    }
  }
  return MENSAJE_GENERICO;
}

export function errorDeRed(): ErrorApi {
  return new ErrorApi(0, MENSAJE_RED);
}
