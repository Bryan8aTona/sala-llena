import { Link, Outlet } from "react-router";
import { useDatosCobro } from "../../api/cobro";
import { useCerrarSesion, useSesion } from "../../api/sesion";
import { Eventos } from "./Eventos";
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
        <Link className={estilos.enlace} to="/admin/datos-cobro">
          Datos de cobro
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
  const datosCobro = useDatosCobro();

  return (
    <>
      <h1>Tus eventos</h1>
      {/* Mientras carga o si falla, no se avisa nada: solo `null` es «aún no hay datos». */}
      {datosCobro.data === null && (
        <p className={estilos.aviso}>
          Sin datos de cobro no puedes publicar eventos.{" "}
          <Link className="enlace-tactil" to="/admin/datos-cobro">
            Agregar datos de cobro
          </Link>
        </p>
      )}
      <Eventos />
    </>
  );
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
