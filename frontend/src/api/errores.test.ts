import { expect, test } from "vitest";
import { ErrorApi, errorDeRed, erroresPorCampo, mensajeDeError } from "./errores";

// RNF-10: todo texto para el usuario va en español de México, de tú.
test("usa el detail del servidor, que ya viene en español", () => {
  expect(mensajeDeError(400, { detail: "Usuario o contraseña incorrectos." })).toBe(
    "Usuario o contraseña incorrectos.",
  );
  expect(
    mensajeDeError(429, { detail: "Demasiados intentos. Inténtalo de nuevo en 1 minuto." }),
  ).toBe("Demasiados intentos. Inténtalo de nuevo en 1 minuto.");
});

test("los errores por campo se escriben en español sin depender del servidor", () => {
  expect(mensajeDeError(400, { usuario: ["This field is required."] })).toBe("Escribe tu usuario.");
  expect(mensajeDeError(400, { contrasena: ["This field may not be blank."] })).toBe(
    "Escribe tu contraseña.",
  );
});

test("un 5xx o un cuerpo inesperado da un mensaje genérico", () => {
  expect(mensajeDeError(500, "<html>")).toBe(
    "Algo salió mal de nuestro lado. Inténtalo de nuevo en un momento.",
  );
});

test("un fallo de red avisa que revise la conexión", () => {
  const error = errorDeRed();
  expect(error).toBeInstanceOf(ErrorApi);
  expect(error.message).toBe("No pudimos conectar. Revisa tu conexión e inténtalo de nuevo.");
});

// Errores por campo de un 400 (spec 0004): los formularios los ponen bajo cada campo.
test("erroresPorCampo toma el primer mensaje de cada campo", () => {
  expect(
    erroresPorCampo({
      banco: ["Escribe el nombre del banco.", "Otro."],
      cuenta_o_clabe: ["Revisa la CLABE: no es válida."],
    }),
  ).toEqual({
    banco: "Escribe el nombre del banco.",
    cuenta_o_clabe: "Revisa la CLABE: no es válida.",
  });
});

test("erroresPorCampo ignora detail y lo que no es una lista de textos", () => {
  expect(
    erroresPorCampo({
      detail: "Algo.",
      vacio: [],
      numeros: [1, 2],
      texto: "suelto",
      anidado: [{ fila: ["x"] }],
      nulo: null,
      banco: ["Escribe el nombre del banco."],
    }),
  ).toEqual({ banco: "Escribe el nombre del banco." });
});

test.each([null, undefined, "texto", 5, ["a"]])("erroresPorCampo de %j es vacío", (cuerpo) => {
  expect(erroresPorCampo(cuerpo)).toEqual({});
});

test("un 400 con errores por campo da un mensaje general que manda a revisarlos", () => {
  expect(mensajeDeError(400, { banco: ["Escribe el nombre del banco."] })).toBe(
    "Revisa los campos marcados.",
  );
});

test("un 400 sin campos reconocibles sigue dando el mensaje genérico", () => {
  expect(mensajeDeError(400, { banco: [] })).toBe(
    "Algo salió mal de nuestro lado. Inténtalo de nuevo en un momento.",
  );
});

test("detail gana sobre los campos en el mensaje general", () => {
  expect(mensajeDeError(400, { detail: "No pudimos leer los datos enviados.", banco: ["x"] })).toBe(
    "No pudimos leer los datos enviados.",
  );
});

test("un ErrorApi lleva sus campos y por defecto no tiene", () => {
  expect(new ErrorApi(400, "Revisa", { banco: "x" }).campos).toEqual({ banco: "x" });
  expect(new ErrorApi(500, "Mal").campos).toEqual({});
});
