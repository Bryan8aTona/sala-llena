import { afterEach, describe, expect, test, vi } from "vitest";
import {
  aFechaLocal,
  entero,
  formatearFecha,
  formatearMonto,
  formatearReferencia,
} from "./formato";

describe("formatearMonto (RNF-8)", () => {
  test.each([
    ["1234.5", "$1,234.50"],
    ["0", "$0.00"],
    ["1234", "$1,234.00"],
    ["1234.00", "$1,234.00"],
    ["1234567.89", "$1,234,567.89"],
    ["0.5", "$0.50"],
    ["999.999", "$1,000.00"],
    ["0.005", "$0.01"],
    ["-1234.5", "-$1,234.50"],
    ["-0.001", "$0.00"],
    ["-0.005", "-$0.01"],
    ["-999.999", "-$1,000.00"],
    // Un float perdería precisión: 9007199254740993 no es representable como número.
    ["9007199254740993.10", "$9,007,199,254,740,993.10"],
  ])("%s se muestra %s", (entrada, esperado) => {
    expect(formatearMonto(entrada)).toBe(esperado);
  });

  test("rechaza valores que no son un decimal", () => {
    expect(() => formatearMonto("abc")).toThrow();
    expect(() => formatearMonto("")).toThrow();
    expect(() => formatearMonto(".5")).toThrow();
    expect(() => formatearMonto("1e3")).toThrow();
  });
});

describe("formatearFecha (RNF-9)", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  // 2026-07-15 02:30 UTC son las 20:30 del 14 de julio en Ciudad de México (UTC-6, sin horario de verano).
  const utc = "2026-07-15T02:30:00Z";

  test.each(["UTC", "Asia/Tokyo", "America/Los_Angeles", "America/Mexico_City"])(
    "muestra la hora de Ciudad de México con el dispositivo en %s",
    (zona) => {
      vi.stubEnv("TZ", zona);
      expect(formatearFecha(utc)).toBe("14/07/2026, 20:30");
    },
  );

  test("acepta un Date", () => {
    vi.stubEnv("TZ", "Asia/Tokyo");
    expect(formatearFecha(new Date(utc))).toBe("14/07/2026, 20:30");
  });

  test("rechaza fechas sin zona horaria", () => {
    expect(() => formatearFecha("2026-07-15T02:30:00")).toThrow();
  });

  test("acepta un desfase explícito", () => {
    expect(formatearFecha("2026-07-14T20:30:00-06:00")).toBe("14/07/2026, 20:30");
  });

  test("rechaza fechas inválidas", () => {
    expect(() => formatearFecha("no es fecha")).toThrow();
  });
});

describe("aFechaLocal (RNF-9)", () => {
  test.each([
    ["2026-07-15T02:30:00Z", "2026-07-14T20:30"],
    ["2026-07-14T20:30:00-06:00", "2026-07-14T20:30"],
    ["2026-12-31T06:00:00Z", "2026-12-31T00:00"],
    ["2026-01-01T05:59:00Z", "2025-12-31T23:59"],
  ])("%s queda %s en la hora de Ciudad de México", (entrada, esperado) => {
    expect(aFechaLocal(entrada)).toBe(esperado);
  });

  test("rechaza fechas sin zona o inválidas", () => {
    expect(() => aFechaLocal("2026-07-14T20:30")).toThrow();
    expect(() => aFechaLocal("no es fecha")).toThrow();
  });
});

test("RN-19: la referencia se muestra con guion", () => {
  expect(formatearReferencia("K7Q4RT")).toBe("K7Q-4RT");
});

test("entero convierte solo enteros; lo demás se manda tal cual", () => {
  expect(entero(" 12 ")).toBe(12);
  expect(entero("2.5")).toBe("2.5");
  expect(entero("")).toBe("");
});
