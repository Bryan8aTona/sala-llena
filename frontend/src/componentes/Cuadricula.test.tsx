import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { clave } from "../lib/cuadricula";
import { type CeldaVista, Cuadricula } from "./Cuadricula";

const celdas = new Map<string, CeldaVista>([
  [clave(0, 0), { etiqueta: "A1", ocupado: false }],
  [clave(0, 1), { etiqueta: "A2", ocupado: true }],
  [clave(0, 2), { etiqueta: "A3", ocupado: false, detalle: "$200.00" }],
]);

function pintar(edicion: boolean) {
  const onElegir = vi.fn();
  render(
    <Cuadricula
      filas={1}
      columnas={4}
      celdas={celdas}
      elegidas={new Set([clave(0, 2)])}
      edicion={edicion}
      onElegir={onElegir}
    />,
  );
  return onElegir;
}

const boton = (nombre: string) => screen.getByRole("button", { name: nombre }) as HTMLButtonElement;

test("RNF-5: libre, ocupado y elegido se distinguen por marca y nombre, no solo por color", () => {
  pintar(false);

  expect(boton("A1, libre").textContent).toBe("A1");
  expect(boton("A2, ocupado").textContent).toBe("✕A2");
  const elegido = boton("A3, libre, elegido, $200.00");
  expect(elegido.textContent).toBe("✓A3$200.00");
  expect(elegido.getAttribute("aria-pressed")).toBe("true");
  expect(boton("A1, libre").getAttribute("aria-pressed")).toBe("false");
});

test("fuera de la edición no se elige un ocupado ni un pasillo", () => {
  const onElegir = pintar(false);

  expect(boton("A2, ocupado").disabled).toBe(true);
  expect(screen.queryByRole("button", { name: /Pasillo/ })).toBeNull();
  fireEvent.click(boton("A1, libre"));
  expect(onElegir).toHaveBeenCalledWith(0, 0);
});

test("un ocupado que ya estaba elegido se puede soltar", () => {
  const onElegir = vi.fn();
  render(
    <Cuadricula
      filas={1}
      columnas={4}
      celdas={celdas}
      elegidas={new Set([clave(0, 1)])}
      onElegir={onElegir}
    />,
  );

  expect(boton("A2, ocupado, elegido").disabled).toBe(false);
  fireEvent.click(boton("A2, ocupado, elegido"));
  expect(onElegir).toHaveBeenCalledWith(0, 1);
});

test("en edición se eligen el ocupado y el pasillo", () => {
  const onElegir = pintar(true);

  fireEvent.click(boton("A2, ocupado"));
  fireEvent.click(boton("Pasillo, fila 1, columna 4"));
  expect(onElegir.mock.calls).toEqual([
    [0, 1],
    [0, 3],
  ]);
});
