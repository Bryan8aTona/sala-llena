import { type FormEvent, useState } from "react";
import { Navigate, useLocation } from "react-router";
import { useIniciarSesion, useSesion } from "../../api/sesion";
import estilos from "./Entrar.module.css";

/** Solo se vuelve a rutas internas de administración (sin redirecciones abiertas). */
function destinoSeguro(desde: unknown): string {
  const ruta = typeof desde === "string" ? desde : "";
  const esAdmin = ruta === "/admin" || ruta.startsWith("/admin/");
  const interna = esAdmin && ruta !== "/admin/entrar";
  return interna ? ruta : "/admin";
}

export function Entrar() {
  const location = useLocation();
  const sesion = useSesion();
  const iniciar = useIniciarSesion();
  const [usuario, setUsuario] = useState("");
  const [contrasena, setContrasena] = useState("");

  if (sesion.data) {
    return <Navigate to={destinoSeguro(location.state?.desde)} replace />;
  }

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    iniciar.mutate({ usuario, contrasena });
  }

  return (
    <main className={estilos.pagina}>
      <form className={estilos.formulario} onSubmit={enviar}>
        <h1>Entrar</h1>
        <label className={estilos.campo}>
          Usuario
          <input
            className={estilos.entrada}
            name="usuario"
            value={usuario}
            onChange={(e) => setUsuario(e.target.value)}
            autoComplete="username"
            autoCapitalize="none"
            autoCorrect="off"
            spellCheck={false}
          />
        </label>
        <label className={estilos.campo}>
          Contraseña
          <input
            className={estilos.entrada}
            name="contrasena"
            type="password"
            value={contrasena}
            onChange={(e) => setContrasena(e.target.value)}
            autoComplete="current-password"
          />
        </label>
        {iniciar.error && (
          <p className={estilos.error} role="alert">
            {iniciar.error.message}
          </p>
        )}
        <button className={estilos.boton} type="submit" disabled={iniciar.isPending}>
          {iniciar.isPending ? "Entrando…" : "Entrar"}
        </button>
      </form>
    </main>
  );
}
