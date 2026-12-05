# ADR 0008: Aislamiento por cuenta en las consultas

- **Estado:** aceptada
- **Fecha:** 2026-12-05

## Contexto
RN-1 exige que una cuenta nunca lea ni modifique datos de otra, y que un recurso ajeno responda «no encontrado», igual que uno inexistente. RNF-2 pide una prueba por cada ruta de administración.

## Decisión
- `datos/` expone consultas con alcance, `de_cuenta(cuenta)`, para eventos y todo lo que cuelga de ellos (lugares, apartados, gastos, historial). Los casos de uso de administración reciben siempre la `cuenta` de la sesión y solo buscan a través de ellas.
- Un recurso fuera del alcance produce el mismo 404 que uno inexistente.
- Una prueba paramétrica recorre todas las rutas registradas bajo `/api/admin/`, crea datos con la cuenta A y los pide con la sesión de la cuenta B. Falla si alguna ruta nueva no está cubierta.

## Alternativas descartadas
- Row-level security de PostgreSQL o un esquema por cuenta: protege a nivel de base, pero complica las migraciones, las pruebas y la conexión por petición, y es desproporcionado para unas cuantas cuentas creadas a mano.
- Filtrar por cuenta en cada vista: depende de no olvidarlo nunca y se dispersa por toda la API.

## Consecuencias
- El aislamiento depende de una disciplina, pero hay un solo lugar donde aplicarla y una prueba que detecta rutas nuevas sin cubrir.
- `RegistroHistorial` guarda la cuenta para filtrar sin uniones.
