import { Navigate, Outlet, useLocation } from "react-router";
import { useSesion } from "../api/sesion";
import estilos from "./RutaProtegida.module.css";

/** Deja pasar solo con sesión; sin ella manda a entrar y recuerda la ruta pedida. */
export function RutaProtegida() {
  const location = useLocation();
  const sesion = useSesion();

  if (sesion.isPending) {
    return (
      <p className={estilos.estado} role="status">
        Cargando…
      </p>
    );
  }
  if (sesion.isError) {
    return (
      <div className={estilos.estado}>
        <p role="alert">{sesion.error.message}</p>
        <button type="button" className={estilos.boton} onClick={() => sesion.refetch()}>
          Reintentar
        </button>
      </div>
    );
  }
  if (!sesion.data) {
    return <Navigate to="/admin/entrar" replace state={{ desde: location.pathname }} />;
  }
  return <Outlet />;
}
