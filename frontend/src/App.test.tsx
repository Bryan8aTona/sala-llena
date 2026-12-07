import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { expect, test } from "vitest";
import { App } from "./App";

test("la portada muestra el nombre de la aplicación", () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(screen.getByRole("heading", { name: "Sala llena" })).toBeDefined();
  expect(
    screen
      .getByRole("link", { name: "Administrar mis eventos" })
      .classList.contains("enlace-tactil"),
  ).toBe(true);
});
