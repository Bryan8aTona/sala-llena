import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import { App } from "./App";
import { conectarExpiracion } from "./api/sesion";
import "./estilos/base.css";

const raiz = document.getElementById("root");
if (!raiz) {
  throw new Error("Falta el elemento #root en index.html");
}

const consultas = new QueryClient();
conectarExpiracion(consultas);

createRoot(raiz).render(
  <StrictMode>
    <QueryClientProvider client={consultas}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
