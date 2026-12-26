import { Link, Route, Routes } from "react-router";
import { RutaProtegida } from "./componentes/RutaProtegida";
import { DatosCobro } from "./paginas/admin/DatosCobro";
import { EditorLugares } from "./paginas/admin/EditorLugares";
import { Entrar } from "./paginas/admin/Entrar";
import { EventoDetalle } from "./paginas/admin/EventoDetalle";
import { EventoNuevo } from "./paginas/admin/EventoNuevo";
import { Gastos } from "./paginas/admin/Gastos";
import { InicioAdmin, MarcoAdmin, NoEncontrada } from "./paginas/admin/MarcoAdmin";
import { Ventas } from "./paginas/admin/Ventas";

function Portada() {
  return (
    <main>
      <h1>Sala llena</h1>
      <Link className="enlace-tactil" to="/admin">
        Administrar mis eventos
      </Link>
    </main>
  );
}

export function App() {
  return (
    <Routes>
      <Route path="/" element={<Portada />} />
      <Route path="/admin/entrar" element={<Entrar />} />
      <Route path="/admin" element={<RutaProtegida />}>
        <Route element={<MarcoAdmin />}>
          <Route index element={<InicioAdmin />} />
          <Route path="eventos/nuevo" element={<EventoNuevo />} />
          <Route path="eventos/:id" element={<EventoDetalle />} />
          <Route path="eventos/:id/lugares" element={<EditorLugares />} />
          <Route path="eventos/:id/ventas" element={<Ventas />} />
          <Route path="eventos/:id/gastos" element={<Gastos />} />
          <Route path="datos-cobro" element={<DatosCobro />} />
          <Route path="*" element={<NoEncontrada />} />
        </Route>
      </Route>
      <Route
        path="*"
        element={
          <main>
            <NoEncontrada />
          </main>
        }
      />
    </Routes>
  );
}
