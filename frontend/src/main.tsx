import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import { App } from "./App";
import { alExpirarSesion } from "./api/cliente";
import { claveSesion } from "./api/sesion";
import "./estilos/base.css";

const raiz = document.getElementById("root");
if (!raiz) {
  throw new Error("Falta el elemento #root en index.html");
}

const consultas = new QueryClient();
// Si el servidor dice que la sesión caducó, las rutas protegidas mandan a entrar.
alExpirarSesion(() => consultas.setQueryData(claveSesion, null));

createRoot(raiz).render(
  <StrictMode>
    <QueryClientProvider client={consultas}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
