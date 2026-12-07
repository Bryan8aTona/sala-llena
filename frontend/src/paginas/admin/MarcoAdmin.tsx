import { Link, Outlet } from "react-router";
import { useCerrarSesion, useSesion } from "../../api/sesion";
import estilos from "./MarcoAdmin.module.css";

/** Marco común de las pantallas de administración: encabezado con la cuenta y salida. */
export function MarcoAdmin() {
  const sesion = useSesion();
  const cerrar = useCerrarSesion();

  return (
    <div className={estilos.marco}>
      <header className={estilos.encabezado}>
        <Link className={estilos.enlace} to="/admin">
          Sala llena
        </Link>
        <span className={estilos.cuenta}>{sesion.data?.nombre}</span>
        <button
          className={estilos.boton}
          type="button"
          onClick={() => cerrar.mutate()}
          disabled={cerrar.isPending}
        >
          Cerrar sesión
        </button>
      </header>
      {cerrar.error && (
        <p className={estilos.error} role="alert">
          {cerrar.error.message}
        </p>
      )}
      <main className={estilos.contenido}>
        <Outlet />
      </main>
    </div>
  );
}

export function InicioAdmin() {
  return <h1>Tus eventos</h1>;
}

export function NoEncontrada() {
  return (
    <>
      <h1>No encontramos esta página</h1>
      <Link className="enlace-tactil" to="/admin">
        Volver al inicio
      </Link>
    </>
  );
}
