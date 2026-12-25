import { expect, test } from "vitest";
import {
  aPedidos,
  clave,
  completar,
  conPasillo,
  desdeLugares,
  etiquetaSugerida,
} from "./cuadricula";

const lugar = (id: number, fila: number, columna: number, etiqueta: string) => ({
  id,
  fila,
  columna,
  etiqueta,
  precio: null,
  ocupado: false,
});

test("RN-9: sugiere letra de fila y número de columna, hasta la fila 50", () => {
  expect(etiquetaSugerida(0, 0, new Set())).toBe("A1");
  expect(etiquetaSugerida(1, 9, new Set())).toBe("B10");
  expect(etiquetaSugerida(26, 0, new Set())).toBe("AA1");
  expect(etiquetaSugerida(49, 49, new Set())).toBe("AX50");
});

test("RN-9: no sugiere una etiqueta ya usada, sin distinguir mayúsculas ni espacios", () => {
  const celdas = completar(desdeLugares([lugar(1, 0, 0, " a2 ")], 1, 1), 1, 3);

  expect(aPedidos(celdas, 1, 3).lugares.map((x) => x.etiqueta)).toEqual([" a2 ", "A3", "A4"]);
});

test("las celdas sin lugar guardado son pasillo y no se envían", () => {
  const celdas = desdeLugares([lugar(1, 0, 1, "A2")], 1, 2);

  expect(celdas.get(clave(0, 0))?.pasillo).toBe(true);
  expect(aPedidos(celdas, 1, 2)).toEqual({
    claves: [clave(0, 1)],
    lugares: [{ id: 1, fila: 0, columna: 1, etiqueta: "A2", precio: null }],
  });
});

test("reducir deja fuera sin borrar: al volver a ampliar regresan con su id", () => {
  const inicial = desdeLugares([lugar(1, 0, 0, "A1"), lugar(2, 0, 1, "Palco")], 1, 2);
  const reducida = completar(inicial, 1, 1);

  expect(aPedidos(reducida, 1, 1).lugares.map((x) => x.id)).toEqual([1]);
  const ampliada = completar(reducida, 1, 2);
  expect(aPedidos(ampliada, 1, 2).lugares.map((x) => [x.id, x.etiqueta])).toEqual([
    [1, "A1"],
    [2, "Palco"],
  ]);
});

test("un precio vacío se envía como nulo y uno escrito, sin espacios", () => {
  const celdas = new Map(completar(new Map(), 1, 2));
  const segunda = celdas.get(clave(0, 1));
  if (segunda) celdas.set(clave(0, 1), { ...segunda, precio: " 200 " });

  expect(aPedidos(celdas, 1, 2).lugares).toEqual([
    { fila: 0, columna: 0, etiqueta: "A1", precio: null },
    { fila: 0, columna: 1, etiqueta: "A2", precio: "200" },
  ]);
});

test("quitar el pasillo conserva la etiqueta, o sugiere una si falta o ya está usada", () => {
  const vacia = desdeLugares([lugar(1, 0, 0, "A2")], 1, 2);
  expect(conPasillo(vacia, 0, 1, false).get(clave(0, 1))?.etiqueta).toBe("A3");

  const quitada = conPasillo(vacia, 0, 0, true);
  expect(conPasillo(quitada, 0, 0, false).get(clave(0, 0))).toMatchObject({
    id: 1,
    etiqueta: "A2",
    pasillo: false,
  });
});
