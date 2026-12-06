import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { App } from "./App";

test("muestra el nombre de la aplicación", () => {
  render(<App />);
  expect(screen.getByRole("heading", { name: "Sala llena" })).toBeDefined();
});
