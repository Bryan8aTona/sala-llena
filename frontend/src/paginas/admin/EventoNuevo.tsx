import { useNavigate } from "react-router";
import { useCrearEvento } from "../../api/eventos";
import { FormularioEvento } from "./FormularioEvento";
import estilos from "./FormularioEvento.module.css";

export function EventoNuevo() {
  const crear = useCrearEvento();
  const navegar = useNavigate();

  return (
    <section className={estilos.pagina}>
      <h1>Crear evento</h1>
      <FormularioEvento
        guardando={crear.isPending}
        error={crear.error}
        guardado={false}
        onGuardar={(cuerpo, alFallar) =>
          crear.mutate(cuerpo, {
            onSuccess: (evento) => navegar(`/admin/eventos/${evento.id}`),
            onError: alFallar,
          })
        }
      />
    </section>
  );
}
