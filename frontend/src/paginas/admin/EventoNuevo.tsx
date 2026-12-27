import { Navigate, useNavigate } from "react-router";
import { claveEventos, type Evento, useCrearEvento } from "../../api/eventos";
import { useAviso, useGuardadoPrevio } from "../../api/guardado";
import { GuardadoEnCurso } from "../../componentes/SinConexion";
import { FormularioEvento } from "./FormularioEvento";
import estilos from "./FormularioEvento.module.css";

export function EventoNuevo() {
  const crear = useCrearEvento();
  const navegar = useNavigate();
  const previo = useGuardadoPrevio<Evento>(claveEventos);
  const falloPrevio = useAviso(previo.avisar);

  // Se creó mientras se esperaba aquí: se abre igual que sin haber salido.
  if (previo.datos) {
    return <Navigate to={`/admin/eventos/${previo.datos.id}`} replace />;
  }

  return (
    <section className={estilos.pagina}>
      <h1>Crear evento</h1>
      {/* Un formulario ahora invitaría a crearlo dos veces. */}
      {previo.estado === "pending" ? (
        <GuardadoEnCurso enPausa={previo.enPausa}>Guardando tu evento…</GuardadoEnCurso>
      ) : (
        <>
          {falloPrevio && crear.isIdle && (
            <p className={estilos.error} role="alert">
              No pudimos confirmar si tu evento se guardó. Revisa tus eventos antes de crearlo otra
              vez.
            </p>
          )}
          <FormularioEvento
            guardando={crear.isPending}
            enPausa={crear.isPaused}
            error={crear.error}
            guardado={false}
            onGuardar={(cuerpo) =>
              crear.mutate(cuerpo, {
                onSuccess: (evento) => navegar(`/admin/eventos/${evento.id}`),
              })
            }
          />
        </>
      )}
    </section>
  );
}
