# Metodología de desarrollo de software orquestado con IA

Exportada el 26 de noviembre de 2026. La fuente de verdad es el documento original; esta copia se actualiza exportándolo de nuevo.

## 1. Propósito y principios

Esta metodología define cómo una persona orquesta y un agente de código ejecuta un proyecto de software, en cualquier stack. Su núcleo es un **harness**: reglas que se ejecutan solas, checks que pasan o fallan y un humano que decide en tres puntos de control.

### Principios

1. **El humano decide qué se hace y cuándo está bien; el agente decide cómo y lo ejecuta.**
2. **Si algo debe pasar siempre, es un mecanismo, no una instrucción.** Las instrucciones son consejos; los hooks, el lint y la CI son garantías.
3. **Nada está terminado sin evidencia que pase o falle.** Un agente se detiene cuando el trabajo *parece* listo; el check es lo que distingue "parece" de "está".
4. **El contexto es el recurso escaso.** Poco, relevante y fresco: una sesión por tarea y lo demás bajo demanda.
5. **Mínimo necesario.** Cada herramienta, skill o agente entra solo si resuelve una fricción observada; si no se usa, se borra.
6. **Agnóstico, en dos capas.** Las reglas viven en el repo, en archivos que cualquier agente puede leer. La capa propia de una herramienta (hooks, skills, configuración) acelera y refuerza, pero no contiene ninguna regla que no exista ya en la capa agnóstica (sección 3).
7. **Lo que debe sobrevivir a la sesión va al repo o al issue.** El chat es desechable.

El nivel al que apunta esta metodología es la **ingeniería asistida**: diseñar el sistema (specs, checks, revisión) dentro del cual el agente programa. La sección 11 ubica cada concepto de IA en ese marco.

## 2. Reparto de papeles

El humano es dueño del **qué**, de los **criterios de aceptación** y de lo **irreversible**. El agente es dueño del **cómo** dentro de esos límites. La atención humana se concentra en tres puntos de control y no en mirar la implementación en vivo.

| Actividad | Humano | Agente |
| --- | --- | --- |
| Objetivo, alcance y prioridades | Decide | Pregunta, propone y señala huecos |
| Spec y criterios de aceptación | Aprueba (control 1) | Entrevista y redacta |
| Plan técnico | Aprueba si toca más de un módulo, una regla de negocio, datos o seguridad (control 2) | Explora y propone |
| Implementación y pruebas | No interviene salvo que el agente pregunte o se atore | Ejecuta e itera hasta que los checks pasen |
| Revisión | Lee el diff y la evidencia (control 3) | Se autorrevisa en un contexto limpio y corrige |
| Merge | Decide | Prepara el PR |
| Despliegue, borrados, publicaciones, gastos | Ejecuta | Da el comando exacto |
| Mejora del harness | Aprueba cada mecanismo nuevo | Detecta fricciones y propone el mecanismo |

### Los tres puntos de control

1. **Spec aprobada.** Antes de escribir código: qué se construye, qué queda fuera, casos borde y cómo se demostrará que funciona. Corregir aquí cuesta minutos; después cuesta sesiones.
2. **Plan aprobado.** Solo para cambios medianos o grandes (ver la tabla de tamaños en la sección 5). Se revisa en modo plan, antes de que el agente toque archivos.
3. **PR revisado.** Se revisa la evidencia (salida de las compuertas, capturas, hallazgos del revisor) y el diff. Si no puedes explicar el diff, no lo apruebes: pídele al agente que te lo explique hasta que puedas.

Fuera de estos tres puntos, el humano interviene solo si el agente pregunta, si se atora o si cambia el rumbo del producto.

## 3. El harness

El harness es todo lo que rodea al modelo para que produzca software de calidad: instrucciones, procedimientos, permisos, automatizaciones y checks. Vive versionado en el repo, y sus capas se dividen en dos clases: las **consultivas** (el agente las lee y puede fallar al seguirlas) y las **deterministas** (se ejecutan siempre).

| Capa | Dónde vive | Qué contiene | Cuándo se carga | Clase |
| --- | --- | --- | --- | --- |
| Instrucciones del repo | `AGENTS.md` (+ `CLAUDE.md`) | Comandos, convenciones, arquitectura en pocas líneas, trampas técnicas | Al iniciar cada sesión | Consultiva |
| Reglas por área | `.claude/rules/*.md` con `paths:` | Convenciones de una parte del código (API, pruebas, UI) | Al tocar archivos de esa ruta | Consultiva |
| Documentos del producto | `docs/` | Brief, requerimientos, arquitectura, modelo de datos, decisiones (ADR), specs | Bajo demanda, citados con `@` | Fuente de verdad |
| Skills | `.claude/skills/<nombre>/SKILL.md` | Procedimientos repetibles: kickoff, ciclo de issue, verificación | Al invocarlos (`/nombre`) o cuando aplican | Consultiva |
| Subagentes | `.claude/agents/<nombre>.md` | Roles con contexto aislado, herramientas y modelo propios | Al delegar | Consultiva, aislada |
| Hooks | `.claude/settings.json` | Formateo tras editar, bloqueos, compuertas al terminar | En eventos del ciclo del agente | Determinista |
| Permisos y sandbox | `.claude/settings.json` | Qué se permite, qué se bloquea, aislamiento de archivos y red | Siempre | Determinista |
| Herramientas externas | CLIs (`gh`, CLI del proveedor) y MCP | Acceso a GitHub, base de datos, navegador | Al usarse | Según permisos |
| Calidad automática | Configuración de lint, tipos, pruebas, CI | Compuertas que no dependen del agente | En cada cambio y en cada PR | Determinista |

### Dos capas: lo obligatorio y lo que acelera

| Capa | Qué incluye | Regla |
| --- | --- | --- |
| Agnóstica (obligatoria) | `AGENTS.md`, `scripts/check`, CI, protección de `main`, `docs/` y el procedimiento escrito en esta metodología | Funciona con cualquier agente, o sin agente |
| Claude Code (opcional) | Hooks, skills, subagentes, `.claude/settings.json` y módulos del catálogo (sección 14) | Acelera y refuerza; no contiene ninguna regla que no exista ya en la capa agnóstica |

La prueba es simple: si mañana cambias de herramienta, el proyecto pierde velocidad, pero no reglas. Por ejemplo, el hook que bloquea el push a `main` refuerza una regla que ya cubren la protección de rama en GitHub y la línea "Nunca" de `AGENTS.md`.

### Instrucciones agnósticas: `AGENTS.md` primero

Las reglas del proyecto van en `AGENTS.md`, un archivo que leen varias herramientas (Claude Code, Jules, Gemini CLI y otras). `CLAUDE.md` queda mínimo: importa `AGENTS.md` y agrega solo lo exclusivo de Claude Code.

```markdown
# CLAUDE.md
@AGENTS.md

## Solo para Claude Code
- Al compactar, conserva la lista de archivos modificados y el comando de verificación.
- Para revisar un diff usa el subagente `revisor`.
```

Si existen ambos archivos y `CLAUDE.md` no importa `AGENTS.md`, Claude Code lee solo `CLAUDE.md`; por eso el import es obligatorio. La guía oficial recomienda que cada `CLAUDE.md` tenga menos de 200 líneas: lo que solo aplica a una parte del código va en `.claude/rules/` con `paths:`, y lo que es procedimiento va en una skill.

### Dónde va cada regla

Para cada regla nueva, elige el mecanismo **más fuerte** que la pueda cubrir:

| Si la regla... | Mecanismo | Ejemplo |
| --- | --- | --- |
| Se puede comprobar en el código | Prueba o regla de lint | Una capa de UI no importa la capa de datos; cada regla de negocio tiene su prueba |
| Debe cumplirse siempre, en cualquier tarea | Hook o regla de bloqueo | Formatear tras cada edición; impedir editar `.env`, hacer push a `main` o desplegar |
| Es un procedimiento de varios pasos | Skill | Ciclo de un issue; verificación E2E; cierre de PR |
| Aplica solo a una parte del código | `.claude/rules/` con `paths:` | Convenciones de endpoints solo en `backend/` |
| Es contexto general que no se deduce del código | `AGENTS.md` | Comandos, arquitectura, trampa técnica conocida |
| Es preferencia personal, no del proyecto | Memoria del usuario (`~/.claude/`) | Idioma, tono, "recomienda una sola opción" |

### Estructura de referencia

```text
repo/
├── AGENTS.md                  # reglas del proyecto (cualquier agente)
├── CLAUDE.md                  # @AGENTS.md + lo exclusivo de Claude Code
├── LICENSE                    # si el proyecto es público
├── docs/
│   ├── metodologia.md         # esta metodología, exportada
│   ├── catalogo.md            # módulos opcionales y sus filtros (sección 14)
│   ├── brief.md               # kickoff: objetivo, alcance, decisiones base
│   ├── requerimientos.md      # reglas con ID
│   ├── arquitectura.md
│   ├── modelo-datos.md
│   ├── decisiones/            # ADR: una decisión por archivo
│   └── specs/                 # una spec por feature grande
├── .claude/
│   ├── settings.json          # permisos, bloqueos, hooks, módulos activos
│   ├── hooks/                 # scripts de los hooks
│   ├── rules/                 # reglas por área, con paths:
│   ├── skills/                # procedimientos: arranque, spec, issue
│   └── agents/                # subagentes propios (revisor)
├── scripts/check              # un solo comando que corre todas las compuertas
└── .github/                   # CI con el mismo check; plantillas de issue y PR
```

## 4. Ciclo de vida del proyecto

Un proyecto pasa por cinco fases antes de la primera feature y una al final. La regla central: **el harness y las compuertas existen antes que el primer issue de producto**, porque todo lo que llega tarde (lint, tipos, CI, entornos) se paga después con commits enormes de corrección.

| Fase | Conduce | Cómo se hace | Salida | Criterio de salida |
| --- | --- | --- | --- | --- |
| 0. Kickoff | Humano | Skill `/arranque 0`: el agente entrevista con preguntas de opción múltiple | `docs/brief.md` | Están decididas las preguntas base (abajo) |
| 1. Requerimientos | Humano + agente | El agente redacta a partir del brief; el humano corrige | `docs/requerimientos.md` con reglas numeradas, casos borde y requisitos no funcionales | Cada regla tiene ID y es verificable |
| 2. Diseño técnico | Agente, en modo plan | Propone capas, módulos, flujo de datos y modelo; registra cada decisión con su porqué | `arquitectura.md`, `modelo-datos.md`, primeras ADR | La lógica de negocio queda separada de UI y datos |
| 3. Andamiaje y harness | Agente | Estructura, compuertas, entorno de pruebas aislado, `settings.json`, skills y subagente base. Corre `/run-skill-generator`, propone `AGENTS.md` (tú lo recortas), revisa el catálogo de módulos (sección 14) y agrega `LICENSE` si el proyecto es público | Repo con `scripts/check` y CI en verde con una prueba trivial | Un cambio de prueba pasa el ciclo completo de la sección 5 |
| 4. Backlog | Agente propone, humano prioriza | Un issue por cambio, con tamaño y criterios verificables; issues de discusión para decisiones abiertas | Backlog priorizado en GitHub | El primer issue está listo para spec |
| 5. Desarrollo | Ciclo por issue | Sección 5 | Producto incremental | — |
| 6. Cierre | Humano + agente | Retrospectiva del proyecto y del harness (sección 10) | Lecciones y mejoras a `taller` | Lo que sirvió está en `taller` |

### Preguntas base del kickoff

El brief no está completo hasta responder estas preguntas. Son las decisiones que, si llegan tarde, obligan a migraciones costosas:

- **Dónde vive y quién la mantiene.** Esto decide el backend (servicio gestionado o servidor propio) antes de elegir tecnologías.
- **Stack y versión del lenguaje,** con tipado estricto desde el inicio cuando el lenguaje lo permita.
- **Entornos.** Cómo se aísla la prueba de producción y qué guardia impide que una prueba toque producción.
- **Usuario final y dispositivos.** La matriz de resoluciones o plataformas objetivo.
- **Compuertas.** Qué comandos definen "verde" para este stack (sección 6).
- **Fuente y licencia de assets,** y dónde se dan los créditos.
- **Guía de tono** para textos que ve el usuario final, si los hay.
- **Qué es irreversible** en este proyecto y quién lo ejecuta.
- Licencia del proyecto, si va a ser público.

Las respuestas de cada proyecto (proveedor, dispositivos, assets, tono) van en su brief y en su `AGENTS.md`, nunca en esta metodología.

## 5. Ciclo por issue

Cada issue recorre el mismo ciclo, pero su tamaño decide cuántos pasos lleva. La parte central, de la implementación a la autorrevisión, la hace el agente solo; el humano entra en los tres puntos de control.

```mermaid
flowchart TD
  A[Elegir issue: S, M o L] --> B{¿L?}
  B -- sí --> C[Spec con /spec] --> C1[[Control 1: aprobar spec]] --> D
  B -- no --> D{¿M o L?}
  D -- sí --> E[Plan en modo plan] --> E1[[Control 2: aprobar plan]] --> F
  D -- no --> F[Línea base: scripts/check]
  F --> G[Implementación: pruebas primero]
  G --> H{¿check y /verify pasan?}
  H -- no: corrige --> G
  H -- sí --> I[Revisión en dos etapas: revisor de spec + /code-review]
  I -- hallazgos --> G
  I -- sin hallazgos --> J[PR con evidencia y CI]
  J --> K[[Control 3: diff y evidencia, merge del dueño]]
  K --> L[Despliegue y validación: lo ejecuta el humano]
```

Las dos flechas de regreso son trabajo del agente: mientras fallen los checks o el revisor tenga hallazgos, el humano no necesita intervenir.

### Tamaño del issue

| Tamaño | Cómo se reconoce | Spec | Plan | Sesiones |
| --- | --- | --- | --- | --- |
| S | El diff se describe en una frase; un archivo o dos | No | No | 1 |
| M | Toca varios archivos de un módulo; sin reglas de negocio nuevas | En el issue (criterios) | Sí, en modo plan | 1 |
| L | Varios módulos, una regla de negocio, datos, seguridad o algo que no sabes cómo hacer | `docs/specs/NNNN-slug.md` | Sí, aprobado por el humano | 2 o más: la spec en una sesión y la implementación en otra limpia |

### Pasos

1. **Elegir el issue (humano).** Se asigna el tamaño si no lo tiene, y con él el esfuerzo de la sesión (sección 7).
2. **Spec (solo L; agente en sesión A, con `/spec`).** El agente te entrevista con preguntas de opción múltiple y escribe la spec: archivos e interfaces, qué queda fuera, casos borde y la verificación de punta a punta. Esta skill usa Opus con esfuerzo alto. Control 1: la apruebas y la sesión A se cierra.
3. **Plan (M y L; sesión B, limpia, en modo plan).** El agente lee la spec, explora el código (con un subagente si la exploración es amplia) y propone el plan. Control 2 para L o para M que toque reglas, datos o seguridad.
4. **Línea base (agente).** Crea la rama desde `main` y corre `scripts/check` antes de tocar código. Si ya falla, se detiene y lo reporta: un arreglo ajeno no se mezcla con el issue.
5. **Implementación (agente, en modo auto).** Para reglas de negocio escribe primero las pruebas que fallan y después el código. Itera hasta que `scripts/check` pase. En un issue L que dura varias sesiones, actualiza la sección "Progreso" de la spec antes de cerrar cada una.
6. **Verificación (agente).** Corre las compuertas y la verificación E2E o visual que pida la spec. Si el cambio tiene comportamiento observable o interfaz, corre `/verify`, que lo prueba como lo usaría una persona. Guarda la evidencia: salida de comandos y capturas.
7. **Revisión en dos etapas, en contexto limpio (agente).** Primero, el subagente revisor compara el diff contra la spec o los criterios: requisitos sin cumplir o sin probar y cambios fuera de alcance. Después, `/code-review` busca errores de corrección, y `/security-review` se suma si el cambio toca autenticación, permisos, datos personales o entradas externas. El agente corrige y vuelve al paso 6. En issues S basta `/code-review`.
8. **PR (agente).** Commit convencional, push y PR con "Closes #N", qué cambia y cómo se probó, con la evidencia real. Espera la CI.
9. **Control 3: revisión y merge (humano).** Lees la evidencia y el diff; si algo no cuadra, se comenta en el PR y el agente corrige.
10. **Despliegue y validación (humano ejecuta, agente prepara).** Build desde `main`, despliegue y prueba del flujo cambiado en producción; lo que salga se registra como issue nuevo.
11. **Cierre (agente propone, humano aprueba).** Si hubo una fricción nueva, se convierte en mecanismo (sección 10). Se borra la rama y se cierra la sesión.

Si el agente necesita una decisión de producto a mitad del ciclo, se detiene y pregunta; no la inventa. Si la respuesta cambia la spec, se actualiza la spec antes de seguir.

## 6. Verificación

Un agente se detiene cuando el trabajo parece terminado. Sin un check que pase o falle, el humano se vuelve el verificador de todo; con él, el agente itera solo hasta cumplir. Por eso cada tarea define antes de empezar **cómo se demostrará que funciona**.

### Un solo comando de verificación

Todas las compuertas se corren con un solo comando, `scripts/check` (o `make check`, o `npm run check`). Lo usan el agente, el hook de cierre, la CI y el humano: un solo criterio de "verde" para todos.

| Compuerta | JavaScript / TypeScript | Python / Django | Java / Spring Boot |
| --- | --- | --- | --- |
| Formato | Prettier | Ruff format | Spotless |
| Lint | ESLint | Ruff | Checkstyle o SpotBugs |
| Tipos | `tsc --noEmit` | mypy o pyright | El compilador |
| Pruebas | Vitest o Jest | pytest | JUnit + Mockito |
| Integración con datos | Emulador o contenedor | pytest + base de datos en contenedor | Testcontainers |
| Build | Build de producción | Chequeos de Django y migraciones | `mvn verify` |

Las herramientas son referencias; cada brief fija las suyas. Lo que no cambia es el principio: **todo lo que se pueda comprobar en el código, se comprueba en el código**.

### Pirámide de pruebas

| Nivel | Qué cubre | Cuándo corre |
| --- | --- | --- |
| Unitarias | Lógica de negocio pura: reglas, cálculos, validaciones, casos borde | Siempre, en `check` y en CI |
| Integración | API, base de datos y reglas de seguridad contra un entorno aislado | En `check` y en CI |
| Componentes de UI | Pantallas, componentes y su estado | En `check` y en CI |
| E2E y visual | Flujos críticos completos y layout en los dispositivos objetivo | Antes del PR en cambios de UI, y en CI |
| Manual en producción | El flujo cambiado, tras desplegar | Después del despliegue |

En proyectos con interfaz, la verificación visual también se escribe como prueba E2E con aserciones medibles sobre los dispositivos objetivo del brief. Las capturas quedan como evidencia, no como el check.

### Qué tan fuerte es el cierre

| Nivel | Mecanismo | Cuándo usarlo |
| --- | --- | --- |
| En el prompt | "Corre `scripts/check` e itera hasta que pase" | Siempre; es lo mínimo |
| En la sesión | `/goal` con la condición ("`scripts/check` en verde y la prueba E2E de la spec pasando") | Issues M y L |
| Determinista | Hook `Stop` que corre `scripts/check` e impide cerrar el turno si falla | Desde la fase 3, en todo el proyecto |
| Como usuario | `/verify`: ejecuta la aplicación y prueba el cambio como lo haría una persona | Todo cambio con comportamiento observable o interfaz |
| Segunda opinión | Revisión en dos etapas: revisor contra la spec y luego `/code-review` (más `/security-review` cuando aplica) | Issues M y L; en S, solo `/code-review` |

Cada etapa de la revisión tiene un solo trabajo. El revisor solo responde si se construyó lo que pide la spec, y nada más; `/code-review` solo busca errores de corrección. Separarlas evita que pase por bueno un código correcto que no cumple la spec, o una spec cumplida con errores. Ninguna reporta estilo ni preferencias: un revisor al que se le pide encontrar problemas siempre encuentra algunos, y perseguirlos todos produce sobreingeniería.

### Evidencia en el PR

El PR no dice "probado"; muestra la prueba. La sección "Cómo se probó" incluye la línea base, la salida resumida de `scripts/check`, la prueba E2E que cubre la spec, el resultado de `/verify` y capturas cuando hay UI, y los hallazgos de las dos etapas de revisión con su resolución. Revisar evidencia es más rápido que repetir la verificación, y funciona aunque no hayas visto la sesión.

### Definición de terminado

- [ ] La línea base estaba en verde antes de empezar, o el fallo previo quedó reportado aparte.
- [ ] `scripts/check` en verde localmente y en CI.
- [ ] Cada regla de negocio nueva o cambiada tiene prueba, incluidos sus casos borde.
- [ ] La verificación de punta a punta de la spec pasa (M y L), y `/verify` pasó si hay comportamiento observable.
- [ ] Sin hallazgos abiertos del revisor (M y L) ni de `/code-review`.
- [ ] Docs actualizados en el mismo PR: requerimientos, arquitectura y ADR si cambió una decisión.
- [ ] Si hubo fricción nueva, se registró y tiene mecanismo propuesto.

## 7. Contexto, sesiones y modelo

La ventana de contexto es la memoria de trabajo de una sesión, y el rendimiento del modelo baja conforme se llena. Por eso se trabaja con sesiones cortas y enfocadas, y lo que debe sobrevivir pasa a archivos. El modelo y el esfuerzo son el otro recurso de cada sesión: deciden la calidad del razonamiento y cuánto del límite de uso se gasta.

### Reglas de sesión

- **Una sesión por issue,** nombrada con su número (`/rename 42-reservas`). Se retoma con `claude --resume`.
- **`/clear` entre tareas sin relación.** Una sesión que mezcla temas arrastra ruido a todo lo que sigue.
- **Dos correcciones fallidas sobre lo mismo = sesión nueva.** El contexto ya está contaminado con intentos fallidos; un prompt mejor en sesión limpia rinde más.
- **La spec es el puente.** Lo que se decidió en una sesión pasa a la siguiente por escrito, no por memoria.
- **Compactar a propósito, no por desborde.** Mucho antes de que la ventana se llene (como referencia, entre el 40 y el 60 % de lo que muestra `/context`), `/compact` indicando qué conservar; en `CLAUDE.md`, una regla de qué no perder nunca. Si falta mucho trabajo, es mejor escribir el avance en la spec y abrir una sesión nueva.
- **Exploración en subagentes.** Las búsquedas amplias en el código se delegan para que no llenen el contexto principal.
- **Preguntas al margen con `/btw`.** La respuesta no entra al historial de la sesión.
- **Medir.** `/context` muestra qué ocupa la ventana.

### Qué se carga y cuándo

| Siempre (cuesta en cada sesión) | Bajo demanda (cuesta solo cuando se usa) |
| --- | --- |
| `AGENTS.md` / `CLAUDE.md` | Reglas de `.claude/rules/` con `paths:` |
| Memoria automática de Claude Code | Skills |
| Descripciones de skills y subagentes | Documentos de `docs/` citados con `@` |
|  | Resultados de subagentes (solo su resumen) |

No se pega un prompt de kickoff gigante al inicio de cada sesión. Lo permanente va en `AGENTS.md`, lo que es procedimiento va en skills y lo que es del proyecto va en `docs/`.

### Repo, chat y Projects

| Contenido | Dónde vive |
| --- | --- |
| Reglas, decisiones, specs, arquitectura | Repo. Cambian en el mismo PR que el código |
| Discusión de producto e ideas antes de que existan como issue | Un Project de Claude.ai, con los docs del repo como conocimiento. Sin copiar ahí las reglas del harness |
| Comparativas para decidir entre alternativas (diseños, paletas, enfoques técnicos) | Artifact desechable; la decisión final va al issue |
| Conversación y dudas puntuales | Chat; la conclusión se copia al issue o a los docs |

Las reglas viven en un solo lugar. Si aparecen también en las instrucciones del Project o en un prompt de kickoff, tarde o temprano se contradicen.

### Modelo y esfuerzo

El modelo decide la calidad del razonamiento, y el esfuerzo cuánto razonamiento y cuántas llamadas a herramientas se gastan en cada respuesta. Los dos consumen el límite de uso del plan. La regla es la misma que con el contexto: el mínimo que resuelve bien la tarea, y subir solo cuando hay una razón.

**Por defecto:** `opusplan` (Opus en modo plan, Sonnet para ejecutar) con esfuerzo `medium`. Se fija una vez con `/model` y queda como preferencia de usuario.

| Tarea | Modelo | Esfuerzo | Cómo se fija |
| --- | --- | --- | --- |
| Kickoff y diseño (`/arranque`) | Opus | `high` | Frontmatter de la skill |
| Spec de un issue L (`/spec`) | Opus | `high` | Frontmatter de la skill |
| Plan de M y L | Opus, por el modo plan de `opusplan` | El de la sesión | Automático |
| Implementación S | Sonnet | `low` o `medium` | `/effort` antes de `/issue` |
| Implementación M | Sonnet | `medium` | Por defecto |
| Implementación L, o bug en código existente | Sonnet | `high` | `/effort high` antes de `/issue` |
| Revisor contra la spec | Sonnet | `high` | Frontmatter del subagente |
| Exploración amplia del código | Modelo ligero | — | Subagente integrado de exploración |

El esfuerzo del frontmatter de una skill o un subagente gana al de la sesión mientras corren. `/issue` no fija modelo a propósito: si heredara siempre Opus se perdería el ahorro en la implementación, y si heredara siempre Sonnet el plan de los issues L perdería calidad.

**Cuándo subir.**

- Dos intentos fallidos sobre lo mismo: sesión nueva (regla de sesión de arriba) y, en ella, `/model opus` con esfuerzo `high`.
- `xhigh` o `max`, solo para esa sesión puntual y si `high` ya falló. Nunca como default: gastan mucho del límite, y cuando una tarea bien especificada falla, la causa suele estar en la spec, no en el esfuerzo.
- Si a mitad de un issue aparece una decisión de arquitectura, se detiene el issue y la decisión se trata como spec, con Opus.

**Cuándo bajar.** Cambios de texto, renombres, ajustes de configuración y todo lo que se describe en una frase: `/effort low`.

**Fuera de esta política.** Fable (en Pro puede cobrarse con créditos de uso en lugar del límite incluido), `ultracode` (orquesta flujos de trabajo con varios agentes y multiplica el consumo) y el modo rápido (`/fast`), que paga velocidad con más consumo. Si algún día hacen falta, entran como cualquier otra pieza del harness: por una fricción observada.

### Uso del plan

Un plan de suscripción como Pro tiene un límite que se renueva por ventanas de tiempo y otro semanal. Se cuida con hábitos, no con vigilancia constante:

- Una sola sesión de implementación a la vez (sección 8).
- `/clear` o sesión nueva entre issues: un historial largo encarece cada turno.
- Lo pesado (spec y plan de un issue L) al inicio de una ventana de uso, para no quedarte sin límite a la mitad.
- `/usage` una vez por semana y antes de empezar un issue L.
- Si el límite se acaba a mitad de un issue, el avance ya está en la rama y en la sección "Progreso" de la spec; se retoma en una sesión nueva.

## 8. Paralelismo

Por defecto se trabaja con **una sesión de implementación más subagentes**. El paralelismo solo acelera si la verificación es automática y si tu revisión no es ya el cuello de botella; si no, produce más código sin verificar esperando a que lo revises tú.

| Mecanismo | Qué es | Úsalo cuando | No lo uses cuando |
| --- | --- | --- | --- |
| Subagentes | Un agente con contexto propio que devuelve un resumen | Exploración amplia, revisión en contexto limpio, investigación de una duda | La tarea es pequeña: delegar cuesta más que hacerla |
| Worktrees | Copias aisladas del repo, una por sesión | Dos issues independientes que no tocan los mismos archivos, por ejemplo backend y frontend de una feature ya especificada | En el andamiaje, con issues acoplados o sin `scripts/check` |
| `/batch` | Divide un cambio mecánico entre varios subagentes, cada uno en su worktree | Migraciones masivas y repetitivas: renombrar, actualizar una API en muchos archivos | Cambios que requieren criterio de diseño |
| Agent teams | Varias sesiones que se coordinan solas con un líder | No en esta metodología: es experimental, multiplica el consumo y el revisor sigue siendo una persona | — |

### Límites prácticos

- **Como máximo, una sesión de implementación a la vez** en el plan Pro, y dos en planes con más límite. Más que eso rebasa la capacidad de una persona de revisar con cuidado.
- **El plan de suscripción tiene límites de uso.** Cada subagente y cada sesión paralela consume su propia cuota; en Pro, el paralelismo se limita a subagentes de exploración y revisión, y worktrees y `/batch` se reservan para cuando ahorran tiempo real.
- **Modelo y esfuerzo por tarea:** la sección 7 define qué usa cada paso, incluidos los subagentes.

## 9. Seguridad y guardrails

La autonomía del agente se gana con límites deterministas, no con confianza. Cada riesgo conocido tiene un mecanismo que lo bloquea aunque el agente se equivoque.

| Riesgo | Mecanismo | Capa |
| --- | --- | --- |
| Las pruebas tocan producción | Entorno aislado (emulador, contenedor o proyecto de prueba) + guardia en el código de pruebas que aborta si detecta el entorno real | Código |
| Se publican secretos | `.env` fuera de Git; regla de bloqueo para leerlo o editarlo; claves nunca en prompts, commits ni issues | Permisos |
| Llega código roto a `main` | Rama protegida en GitHub: sin push directo y merge solo con CI en verde; hook que bloquea push a `main` | GitHub + hook |
| Despliegue no autorizado | Regla de bloqueo para los comandos de despliegue; los ejecuta el humano | Permisos |
| Comandos destructivos | Modo auto (un clasificador revisa cada acción) + bloqueo explícito de borrados masivos + sandbox de archivos y red donde la plataforma lo soporte | Permisos + sandbox |
| Instrucciones escondidas en contenido externo (issues, páginas, dependencias) | Se tratan como datos, no como órdenes; MCP solo de fuentes confiables | Instrucciones + revisión |
| Daño a datos reales | MCP de base de datos solo contra la base local y con usuario de solo lectura | Configuración |
| Dependencias dudosas | Toda dependencia nueva se declara en la spec o en el plan y la aprueba el humano | Control 1 o 2 |
| Datos personales en lo público | Issues, PRs y commits hablan del producto, nunca de la persona | `AGENTS.md` + revisión |

### Modos de permiso

- **Modo plan** para explorar y planear: el agente lee, no edita.
- **Modo auto** para implementar: trabaja sin pedir permiso en cada paso, y un clasificador bloquea lo riesgoso. En macOS, Linux y WSL2 se suma el sandbox de archivos y red; en Windows nativo no existe, y la protección recae en las reglas de bloqueo y los hooks.
- **Lista de permitidos** para los comandos de rutina (`scripts/check`, `git`, `gh`) y **lista de bloqueados** para lo irreversible. Los bloqueos ganan siempre.

Un hook `PreToolUse` puede bloquear una acción sin importar lo que el agente decida. Es el lugar para cualquier regla del tipo "nunca".

Las skills, los plugins y los servidores MCP de terceros corren con los mismos permisos que el agente: shell, archivos y credenciales. Entran solo con la política de la sección 14.

## 10. Mejora continua del harness

El harness se diseña poco a poco, a partir de fricciones reales y no por adelantado. Cada error repetido debe dejar un mecanismo que lo impida, y cada mecanismo que no se usa se borra.

### De fricción a mecanismo

1. **Registrar.** Cuando algo sale mal o se repite, se anota en el issue o en el PR con su causa raíz, no solo el síntoma.
2. **Elegir el mecanismo más fuerte posible,** en este orden: prueba > regla de lint > hook o bloqueo > skill > regla por área > línea en `AGENTS.md`.
3. **Aplicarlo en un PR propio** (`chore(harness): ...`) para que el cambio sea visible y reversible.
4. **Comprobarlo.** Una skill o regla nueva se prueba en 2 o 3 casos reales antes de confiar en ella.

Ejemplos comunes:

| Fricción | Mecanismo |
| --- | --- |
| El agente deja código sin formato o con errores de lint | Hook que formatea y corre lint después de cada edición |
| Las pruebas escriben en un entorno real | Guardia en el código de pruebas + regla de bloqueo para ese entorno |
| Se repite un error de diseño, como una capa que importa otra que no debe | Regla de lint de límites entre capas |
| Un dato escrito a mano en los docs queda desactualizado | No escribirlo a mano; si hace falta, que lo genere la CI |
| Falta una herramienta a mitad de una tarea | Verificación de herramientas en la skill `/arranque` |
| El mismo procedimiento se repite en varios issues | Skill del proyecto |

### Poda

- Al cerrar cada hito, se revisa `AGENTS.md`: se borra lo que el agente ya hace bien sin la instrucción y lo que ya cubre un mecanismo más fuerte.
- `/doctor prompt-audit` audita las instrucciones y propone recortes, contradicciones y cosas que se pueden deducir del código; `/skill-doctor` revisa las skills del proyecto y señala las que no se usan.
- Con cada modelo nuevo, una pregunta: ¿qué pieza del harness ya no aporta? Lo que compensaba una limitación del modelo anterior se retira.
- Después de los primeros issues, `/fewer-permission-prompts` propone pasar a la lista de permitidos los comandos que aprobaste una y otra vez.
- Si el agente ignora una regla, lo más probable es que el archivo sea demasiado largo, no que la regla necesite mayúsculas.

### Retrospectiva del proyecto

Al terminar un proyecto se revisan tres cosas: el producto (qué funcionó y qué no), el harness (qué skill, hook, subagente o módulo se usó y cuál no) y el consumo del plan (`/usage`, por si la política de modelo y esfuerzo necesita ajuste). Lo que sirvió en dos proyectos pasa a `taller`, el repositorio central del que nacen los proyectos; lo que no se usó se elimina.

## 11. Mapa de conceptos

No todos los conceptos de IA aplican a esta metodología. Muchos sirven para **construir productos con IA**, no para **usar un agente para construir software**. Cada uno entra solo si resuelve un problema observado.

### Niveles de trabajo con IA

| Nivel | Qué hace el humano | Qué hace la IA |
| --- | --- | --- |
| Programación asistida | Escribe el código | Autocompleta, explica, responde dudas |
| Desarrollo asistido | Describe tareas y revisa cada paso | Implementa tareas completas en el repo |
| Ingeniería asistida (objetivo de esta metodología) | Define specs, checks y criterios; decide en los puntos de control | Planea, implementa, verifica y se autorrevisa dentro del sistema |
| Ingeniería del harness | Diseña y mantiene el sistema que guía al agente | Propone mejoras al propio harness a partir de las fricciones |

En la práctica, la ingeniería asistida y la ingeniería del harness van juntas: las secciones 3 y 10 son la segunda.

### Conceptos

| Concepto | Qué es | En esta metodología |
| --- | --- | --- |
| Agente | Un modelo que actúa con herramientas, no solo responde | Claude Code en el repo |
| Agent loop | El ciclo: decidir, usar herramienta, leer resultado, repetir hasta que parece terminado | La razón de exigir checks que pasan o fallan (sección 6) |
| Harness | Todo lo que rodea al modelo para que trabaje bien | Sección 3 |
| Tool calling | El modelo invoca funciones o comandos | CLIs primero (`gh`, proveedor); gastan menos contexto que un MCP equivalente |
| Prompting | Cómo se redacta cada pedido | Prompts por tarea, cortos, con criterio verificable (sección 12) |
| System prompt | Las instrucciones base de cada sesión | En la práctica: `AGENTS.md` / `CLAUDE.md` |
| Context window | La memoria de trabajo de una sesión | Una sesión por issue, `/clear`, compactación (sección 7) |
| Context engineering | Decidir qué entra al contexto, cuándo y cuánto | Lo fijo es corto; lo demás, bajo demanda (sección 7) |
| Memoria corta | Lo que el agente recuerda dentro de la sesión | El contexto de la sesión; desechable |
| Memoria larga | Lo que sobrevive entre sesiones | `AGENTS.md`, `docs/`, issues y memoria automática |
| Skills | Procedimientos reutilizables que se cargan al usarse | Para flujos que se repiten: kickoff, spec, ciclo de issue. Las de terceros, solo con la sección 14 |
| MCP | Protocolo para conectar herramientas externas | Para explorar (navegador, base de datos local); lo repetible se vuelve script |
| A2A | Protocolo para que agentes de distintos sistemas se hablen | No aplica |
| Orchestration | Quién reparte el trabajo y en qué orden | El humano fija qué y cuándo está bien; el agente orquesta dentro del issue |
| Subagents | Agentes con contexto, herramientas y modelo propios | Exploración y revisor en contexto limpio |
| Multi-agent systems | Varios agentes coordinándose solos | No por defecto (sección 8) |
| State graphs | Flujos de agentes modelados como grafos de estados | No aplica; el ciclo por issue ya es el flujo |
| Routing | Elegir modelo según la tarea | Política de modelo y esfuerzo (sección 7): `opusplan` por defecto, Opus con esfuerzo alto en `/arranque` y `/spec`, Sonnet en el revisor y un modelo ligero en la exploración |
| Evals | Casos de prueba para medir si un sistema de IA responde bien | No para el flujo; sí para probar una skill nueva en 2 o 3 casos |
| Guardrails | Límites que impiden acciones indebidas | Hooks, bloqueos, guardia de entornos (sección 9) |
| Sandboxing | Aislamiento de archivos y red | Activo en macOS, Linux y WSL2; en Windows nativo no existe y lo cubren los bloqueos y los hooks |
| Human in the loop | Puntos donde decide una persona | Los tres controles y todo lo irreversible (sección 2) |
| Observability / tracing | Registro detallado de lo que hizo un agente en producción | No aplica al flujo; el equivalente es la evidencia del PR y `/context` |
| Spec-driven development | Escribir una spec verificable antes de implementar | Issues L con spec propia; M con criterios en el issue |
| Worktrees | Copias aisladas del repo para trabajar en paralelo | Máximo dos sesiones de implementación (sección 8) |

Si un proyecto futuro **incluye una función de IA dentro del producto** (un asistente, un clasificador, un agente), entonces sí aplican evals, guardrails del producto, routing, tracing y, si hay varios agentes, state graphs. Eso es otro tipo de trabajo y merece su propia sección en el brief.

## 12. Plantillas

Estas plantillas son el punto de partida de la plantilla de repo. Los textos entre corchetes se reemplazan en cada proyecto.

### `AGENTS.md`

```markdown
# [Proyecto]
[Qué es en 2 frases. Usuario final.]

## Comandos
- Verificar todo: `bash scripts/check`
- Desarrollo: [comando]
- Pruebas de un archivo: [comando]

## Pruebas
- [Framework y dónde viven las pruebas]
- Cada regla de negocio tiene prueba; se escribe antes que el código.

## Estructura
- [Capas y dónde vive la lógica de negocio, en 3–5 líneas]
- Fuente de verdad: docs/requerimientos.md (reglas con ID)

## Estilo
- [Solo lo que el formateador y el lint no cubren; un ejemplo corto vale más que una descripción]

## Flujo de Git
- issue → rama `<tipo>/<número>-<slug>` → PR "Closes #N" → CI verde → merge del dueño.
- Conventional Commits en [idioma]; cuerpo con qué y por qué.

## Límites
- Siempre: correr `bash scripts/check` antes de dar algo por terminado; en issues, PRs y commits hablar del producto, nunca de la persona.
- Preguntar antes: agregar una dependencia; cambiar el modelo de datos o una regla de negocio; tocar la CI o `.claude/`.
- Nunca: push a `main`, merge de un PR, desplegar, leer o editar `.env`, borrar datos.

## Trampas técnicas
- [Solo lo que no se pudo convertir en prueba o lint, con su porqué]
```

Las seis áreas (comandos, pruebas, estructura, estilo, flujo de Git y límites) son las que GitHub encontró en los archivos de instrucciones que mejor funcionan. El agente propone el contenido en `/arranque 3` y tú lo recortas: la meta es unas 80 líneas, escritas a mano o revisadas línea por línea, porque un archivo de contexto largo y autogenerado empeora los resultados y sube el costo.

### Issue

```markdown
Tamaño: [S | M | L]

## Qué
[Cambio observable, en una o dos frases]

## Por qué
[Problema o motivación; enlaza discusiones (#N)]

## Criterios de aceptación
- [ ] [Comportamiento verificable 1]
- [ ] [Caso borde]
- [ ] Regla(s) de requerimientos afectadas: [IDs]
```

### Spec (issues L)

```markdown
# Spec NNNN: [título]  ·  Issue #N

## Objetivo
[Qué problema resuelve, en 2–3 frases]

## Alcance
- Incluye: [...]
- Fuera de alcance: [...]

## Diseño
- Archivos e interfaces que cambian: [...]
- Datos: [tablas, colecciones, migraciones]
- Dependencias nuevas: [ninguna | cuál y por qué]

## Casos borde
- [...]

## Verificación de punta a punta
- [Prueba o comando que demuestra que la feature funciona completa]

## Progreso (solo si dura varias sesiones)
- [x] [Paso terminado]
- [ ] [Paso pendiente]
- Siguiente paso: [qué hace la próxima sesión]
- Decisiones tomadas en el camino: [...]
```

### Pull request

```markdown
Closes #N

## Qué cambia
- [cambio 1]

## Cómo se probó
- scripts/check: [resumen de la salida]
- E2E: [prueba que cubre la spec]
- Capturas: [si hay UI]
- Revisor: [hallazgos y cómo se resolvieron | sin hallazgos]
```

### Subagente revisor (`.claude/agents/revisor.md`)

```markdown
---
name: revisor
description: Compara un diff contra su spec o criterios de aceptación en contexto limpio. Usar antes de abrir un PR de tamaño M o L.
tools: Read, Grep, Glob, Bash
disallowedTools: Write, Edit
model: sonnet
effort: high
---
Recibes un diff (git diff main...HEAD) y su spec o criterios de aceptación.
Responde una sola pregunta: ¿se construyó lo que pide la spec, y solo eso?
Reporta solo:
1. Requisitos o criterios que no están implementados.
2. Requisitos implementados sin una prueba que los demuestre.
3. Cambios fuera del alcance de la spec.
No revises estilo ni busques errores de corrección: de eso se encarga /code-review.
Para cada hallazgo: archivo, línea, qué requisito y cómo comprobarlo.
```

### Prompts de sesión

Entrevista para una spec (sesión A):

```text
Quiero construir [descripción breve] para el issue #N. Entrévistame con preguntas de opción
múltiple sobre implementación, UX, casos borde y riesgos. No preguntes lo obvio. Cuando
hayamos cubierto todo, escribe la spec en docs/specs/NNNN-slug.md con la plantilla del repo.
```

Implementación (sesión B, limpia; en la plantilla `taller`, la skill `/issue N` sigue este mismo procedimiento):

```text
Implementa @docs/specs/NNNN-slug.md (issue #N). Primero corre scripts/check en main y
avísame si falla. Luego entra en modo plan y propón el plan. Tras mi aprobación: rama nueva,
pruebas que fallan para cada regla, código, y repite hasta que scripts/check y la
verificación de la spec pasen. Si hay comportamiento observable, corre /verify. Pide la
revisión al subagente revisor y después corre /code-review; corrige y abre el PR con la
evidencia.
```

## 13. Checklists

### Arranque de proyecto

- [ ] Hooks probados en la máquina de trabajo (en Windows: se bloquea el push estando en `main` y se bloquea el cierre del turno con el check en rojo).
- [ ] Modelo por defecto `opusplan` y esfuerzo `medium` (sección 7).
- [ ] Brief con las preguntas base respondidas, licencia incluida (`docs/brief.md`).
- [ ] Requerimientos con reglas numeradas y verificables.
- [ ] Arquitectura, modelo de datos y primeras ADR.
- [ ] Tipado estricto, formato, lint, pruebas y build configurados.
- [ ] `scripts/check` corre todas las compuertas; la CI corre el mismo comando.
- [ ] Entorno de pruebas aislado + guardia que aborta si apunta al entorno real.
- [ ] Rama `main` protegida en GitHub.
- [ ] `AGENTS.md` propuesto en las seis áreas y recortado a mano (unas 80 líneas); `CLAUDE.md` con `@AGENTS.md`.
- [ ] `/run-skill-generator` corrido y sus propuestas revisadas.
- [ ] `.claude/settings.json`: permitidos, bloqueados, sandbox si la plataforma lo soporta, hook de formato y hook `Stop` con `scripts/check`.
- [ ] Skills base del proyecto y subagente revisor.
- [ ] Catálogo de módulos revisado con los cinco filtros (sección 14); lo aprobado, instalado con alcance de proyecto.
- [ ] `LICENSE` en la raíz, si el proyecto es público.
- [ ] Herramientas instaladas y autenticadas (`gh`, CLI del proveedor).
- [ ] Un cambio de prueba recorrió el ciclo completo por issue.
- [ ] Backlog inicial con tamaños y criterios de aceptación.

### Por cada issue

- [ ] Tamaño asignado (S, M o L) y esfuerzo de la sesión acorde.
- [ ] L: spec aprobada (control 1) y sesión nueva para implementar.
- [ ] M y L: plan aprobado en modo plan (control 2 cuando aplica).
- [ ] Línea base: `scripts/check` en verde antes de tocar código.
- [ ] Pruebas primero para cada regla de negocio.
- [ ] `scripts/check` y la verificación de la spec en verde; `/verify` si hay comportamiento observable.
- [ ] M y L: revisor sin hallazgos abiertos; `/code-review` (y `/security-review` si aplica) atendido.
- [ ] L de varias sesiones: sección "Progreso" de la spec al día.
- [ ] PR con evidencia real; CI en verde.
- [ ] Diff y evidencia revisados y entendidos (control 3); merge.
- [ ] Despliegue desde `main` y validación en producción, si aplica.
- [ ] Fricción nueva registrada y con mecanismo propuesto; rama borrada.

### Cierre de proyecto

- [ ] Retrospectiva del producto: qué funcionó y qué no.
- [ ] Retrospectiva del harness con `/skill-doctor` y `/doctor prompt-audit`: qué skills, hooks, subagentes y módulos se usaron y cuáles no.
- [ ] Con el modelo actual, ¿qué pieza ya no aporta?
- [ ] `/usage`: dónde se fue el consumo y si la política de modelo y esfuerzo necesita ajuste.
- [ ] `AGENTS.md` podado.
- [ ] Lo que sirvió en dos proyectos pasa a `taller`; lo que no se usó se elimina.

## 14. Módulos opcionales y skills de terceros

La base (secciones 3 a 13) sirve a cualquier proyecto. Lo que solo sirve a algunos (dirección de diseño, pruebas de interfaz, guías de un framework, avisos de seguridad) entra como **módulo opcional**: por proyecto y con tu aprobación. El catálogo vive en `docs/catalogo.md` del repositorio central `taller`, y cada proyecto recibe su copia con la plantilla.

Las skills integradas de Claude Code (`/code-review`, `/security-review`, `/verify`) no son módulos: forman parte de la base.

### Los cinco filtros

Un módulo se propone solo si pasa los cinco, en orden:

1. **Hay una señal objetiva en el proyecto:** el stack del brief, una dependencia en el manifiesto (`package.json`, `pyproject.toml`, `pom.xml`), un requisito (un `RNF-n` de accesibilidad o seguridad) o el tipo de producto (web pública, datos personales, pagos).
2. **Hay una necesidad concreta,** no un "por si acaso": un requisito o un issue la pide, o una fricción ocurrió dos veces.
3. **No la cubre ya la base:** ni las skills del proyecto, ni las integradas, ni una compuerta determinista. Si una herramienta en `scripts/check` lo resuelve, se propone la herramienta y no la skill.
4. **El costo cabe:** no rebasa el tope de cuatro módulos automáticos y no compite con uno activo. Si es una auditoría, se propone en modo manual.
5. **El momento es el adecuado** (lista siguiente).

### Cuándo se revisa el catálogo

- En `/arranque 3`, con el brief, los requerimientos y los manifiestos: normalmente de 2 a 4 módulos.
- En el primer issue de un tipo nuevo, como la primera pantalla o la primera API.
- Antes de un hito o de publicar: auditorías manuales de seguridad, accesibilidad o interfaz.
- Ante una fricción repetida, buscando su causa raíz.
- En la retrospectiva, para apagar lo que no se usó.

La IA nunca activa un módulo por su cuenta. Lo propone en una tabla corta (módulo, señal que lo justifica, costo y qué pasa si no se activa), con su recomendación marcada; tú apruebas y el cambio entra en un PR `chore(harness)`.

### Cómo se carga un módulo

- **Por proyecto, nunca a nivel usuario:** lo que sirve a un proyecto no debe cargarse en otro.
- **Lo determinista antes que lo consultivo:** si una herramienta pasa o falla (axe-core, Semgrep), va en `scripts/check`, y la skill solo explica cómo arreglar lo que encontró.
- **Auditorías manuales** con `disable-model-invocation: true`, que no ocupan contexto hasta que se invocan. **Guías automáticas pero acotadas** con `paths`, que se activan solo al tocar archivos que coinciden.
- **Como máximo cuatro módulos automáticos** por proyecto, y nunca dos que compitan por lo mismo.
- **Siempre en la capa de Claude Code:** un módulo acelera o advierte, pero ninguna regla obligatoria depende de él. Si uno resulta indispensable, lo que hace se convierte en compuerta o en una línea de `AGENTS.md`.

### Skills de terceros

Una skill corre con tus permisos: shell, archivos y credenciales. En febrero de 2026, una auditoría de Snyk sobre 3,984 skills públicas encontró que el 13.4 % tenía al menos un problema crítico, y confirmó 76 cargas maliciosas. Por eso hay dos vías:

- **Oficiales de Anthropic:** se instalan directo del marketplace oficial con alcance de proyecto, por ejemplo `claude plugin install frontend-design@claude-plugins-official --scope project`. La activación queda en el `.claude/settings.json` del proyecto.
- **Cualquier otra:** se copia, nunca se instala directo desde su repositorio, con estos pasos.

1. **Origen:** primero empresas con reputación en el tema y autores reconocidos; el resto, solo con una razón fuerte.
2. **Lectura completa** de `SKILL.md`, sus referencias, scripts y hooks. Se descarta si descarga instrucciones o código al ejecutarse, lee `.env` o credenciales, usa la red sin justificación, pide instalar algo fuera del proyecto o tiene código ofuscado.
3. **Licencia:** se prefieren las permisivas (MIT, Apache 2.0). La copia conserva su `LICENSE` en su propia carpeta.
4. **Copia fijada** con un `ORIGEN.md`: repositorio, commit exacto, fecha, licencia y cambios locales. Se recorta lo que no se usa y se ajusta la carga.
5. **Prueba** en dos o tres casos reales: uno en que debe activarse y otro en que no.
6. **Actualización manual,** nunca automática: diff contra la versión nueva y se repiten los pasos 2 a 5.
7. **Retiro** si no se usó en dos proyectos o si Claude Code integró una alternativa.

El primer módulo copiado de terceros, o el primero propio, es la señal para que `taller` pase de plantilla a catálogo instalable con su propio marketplace.

## Fuentes

- [Best practices for Claude Code](https://code.claude.com/docs/en/best-practices): verificación, explorar → planear → implementar, contexto, subagentes, hooks, revisión adversarial, paralelismo.
- [How Claude remembers your project](https://code.claude.com/docs/en/memory): `CLAUDE.md`, `AGENTS.md`, `.claude/rules/` con `paths:`, memoria automática, límite recomendado de 200 líneas.
- [Claude Code docs map](https://code.claude.com/docs/en/claude_code_docs_map.md): skills, subagentes, agent teams, worktrees, `/goal`, `/batch`, revisión de código.
- Model configuration (Claude Code): alias `opusplan`, niveles de esfuerzo y su valor por defecto, `model` y `effort` en el frontmatter de skills y subagentes, uso de Fable con créditos de uso (consultada en noviembre de 2026).
- Comandos integrados de Claude Code: `/code-review`, `/security-review`, `/verify`, `/run-skill-generator`, `/skill-doctor`, `/doctor`, `/fewer-permission-prompts`, `/usage`.
- Anthropic Engineering: Effective harnesses for long-running agents; Harness design for long-running application development (verificar como usuario, evaluador separado, retirar componentes con cada modelo).
- GitHub: How to write a great agents.md (las seis áreas y los límites Siempre / Preguntar antes / Nunca). Gloaguen et al., Evaluating AGENTS.md (2026). Snyk: ToxicSkills (febrero de 2026).
