/** Error de la API con un mensaje ya listo para mostrar al usuario (RNF-10). */
export class ErrorApi extends Error {
  readonly status: number;
  /** Primer mensaje de cada campo de un 400; vacío si el error no es de campos. */
  readonly campos: Record<string, string>;

  constructor(status: number, mensaje: string, campos: Record<string, string> = {}) {
    super(mensaje);
    this.name = "ErrorApi";
    this.status = status;
    this.campos = campos;
  }
}

const MENSAJE_GENERICO = "Algo salió mal de nuestro lado. Inténtalo de nuevo en un momento.";
const MENSAJE_REVISA_CAMPOS = "Revisa los campos marcados.";
const MENSAJE_RED = "No pudimos conectar. Revisa tu conexión e inténtalo de nuevo.";

// Los errores por campo de DRF vienen en el idioma del servidor; aquí se reescriben en español.
const MENSAJES_POR_CAMPO: Record<string, string> = {
  usuario: "Escribe tu usuario.",
  contrasena: "Escribe tu contraseña.",
};

function esObjeto(valor: unknown): valor is Record<string, unknown> {
  return typeof valor === "object" && valor !== null;
}

/** El primer mensaje de cada campo de un 400 de DRF (`{campo: ["mensaje", …]}`). Ignora `detail`
 * y todo lo que no sea una lista cuyo primer elemento es un texto. */
export function erroresPorCampo(cuerpo: unknown): Record<string, string> {
  const campos: Record<string, string> = {};
  if (!esObjeto(cuerpo) || Array.isArray(cuerpo)) {
    return campos;
  }
  for (const [campo, mensajes] of Object.entries(cuerpo)) {
    if (campo !== "detail" && Array.isArray(mensajes) && typeof mensajes[0] === "string") {
      campos[campo] = mensajes[0];
    }
  }
  return campos;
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
  if (Object.keys(erroresPorCampo(cuerpo)).length > 0) {
    return MENSAJE_REVISA_CAMPOS;
  }
  return MENSAJE_GENERICO;
}

export function errorDeRed(): ErrorApi {
  return new ErrorApi(0, MENSAJE_RED);
}
