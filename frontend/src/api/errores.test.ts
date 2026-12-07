import { expect, test } from "vitest";
import { ErrorApi, errorDeRed, mensajeDeError } from "./errores";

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
