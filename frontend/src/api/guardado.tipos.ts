// Comprobación de tipos de `useGuardar`: la revisa `tsc -b`; nadie la importa ni la ejecuta.
import { ErrorApi } from "./errores";
import { useGuardar } from "./guardado";

class ErrorPropio extends ErrorApi {
  readonly propio = "";
}

// Un fallo de red entrega un `ErrorApi`, no la subclase declarada: lo propio de ella no se lee sin
// comprobar antes la clase. Si el tipo del error vuelve a ser solo `TError`, sobran los
// `@ts-expect-error` y `tsc -b` falla.
export function useComprobarTipoDelError() {
  const guardado = useGuardar<null, null, ErrorPropio>({
    clave: [],
    enviar: async () => null,
    destino: () => [],
  });

  // @ts-expect-error: `error` también puede ser un `ErrorApi`.
  guardado.error?.propio;
  if (guardado.error instanceof ErrorPropio) {
    guardado.error.propio;
  }

  guardado.mutate(null, {
    onError: (error) => {
      // @ts-expect-error: lo mismo en el `onError` de `mutate`.
      error.propio;
      if (error instanceof ErrorPropio) {
        error.propio;
      }
    },
  });
}
