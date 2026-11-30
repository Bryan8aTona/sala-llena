# Catálogo de módulos opcionales

Un módulo es una skill, un plugin o una herramienta que solo sirve a algunos proyectos. Nada de este catálogo se activa por defecto: la IA lo propone cuando pasa los cinco filtros, tú apruebas y el cambio entra en un PR `chore(harness)`. Las skills integradas de Claude Code (`/code-review`, `/security-review`, `/verify`) no son módulos: son parte de la base.

## Los cinco filtros, en orden

1. **Hay una señal objetiva en el proyecto:** el stack del brief, una dependencia en el manifiesto (`package.json`, `pyproject.toml`, `pom.xml`), un requisito (`RNF-n` de accesibilidad o seguridad) o el tipo de producto (web pública, datos personales, pagos).
2. **Hay una necesidad concreta,** no un "por si acaso": un requisito o un issue la pide, o una fricción ocurrió dos veces.
3. **No la cubre ya la base:** ni las skills del proyecto, ni las integradas, ni una compuerta determinista. Si una herramienta en `scripts/check` lo resuelve, se propone la herramienta y no la skill.
4. **El costo cabe:** como máximo cuatro módulos automáticos por proyecto, y nunca dos que compitan por lo mismo. Las auditorías se proponen en modo manual.
5. **El momento es el adecuado** (tabla siguiente).

## Cuándo se revisa

| Momento | Qué se revisa | Qué se puede proponer |
| --- | --- | --- |
| `/arranque 3` | Brief, requerimientos y manifiestos | El set inicial, normalmente de 2 a 4 módulos |
| Primer issue de un tipo nuevo (la primera pantalla, la primera API) | La señal nueva | El módulo de esa área |
| Antes de un hito o de publicar | Tipo de producto y datos que maneja | Auditorías manuales de seguridad, accesibilidad o interfaz |
| Fricción repetida | La causa raíz | Un módulo existente o uno nuevo |
| Retrospectiva | `/skill-doctor` y `/plugin` | **Apagar** lo que no se usó |

Cómo se propone: una tabla corta (módulo, señal que lo justifica, costo, qué pasa si no se activa) y una pregunta de opción múltiple con la recomendación marcada. La IA nunca instala un módulo: da el comando y lo corres tú.

## Módulos

"Ola 1" = listo para proponerse desde el primer proyecto. "Ola 2" = se incorpora cuando un proyecto lo pida, con la política de terceros.

| Módulo | Qué aporta | Señal | Carga | Ola | Origen |
| --- | --- | --- | --- | --- | --- |
| `frontend-design` | Dirección estética intencional, contra la interfaz genérica | El proyecto tiene interfaz que ven usuarios finales | Automática | 1 | Oficial (`claude-plugins-official`) |
| `security-guidance` | Avisa de patrones inseguros mientras se escribe (hooks) | Autenticación, pagos o datos personales | Hook | 1 | Oficial (`claude-plugins-official`) |
| `webapp-testing` | Pruebas de flujos web como usuario, con Playwright | El primer issue con interfaz web | Automática, con `paths` | 1 | Anthropic (`anthropics/skills`) |
| Impeccable | Sistema de diseño más exigente que `frontend-design` | Solo si la interfaz es el centro del producto | Manual | 2 | Tercero: copia fijada |
| Web Interface Guidelines | Revisión de reglas de accesibilidad, rendimiento y UX | Antes de cerrar un hito con interfaz | Manual | 2 | Tercero (Vercel): copia fijada |
| `react-best-practices` | Rendimiento y patrones de React y Next.js | `package.json` con React o Next.js | Automática, `paths: **/*.tsx` | 1 | Tercero (Vercel): copia fijada |
| Accesibilidad (axe-core) | Detecta regresiones de accesibilidad en las pruebas E2E | Web pública, o un `RNF` de accesibilidad | Compuerta en `scripts/check` | 2 | Herramienta, no skill |
| Análisis estático (Semgrep) | Busca vulnerabilidades conocidas | Antes de la primera versión pública, o con datos sensibles | Compuerta o manual | 2 | Herramienta, no skill |
| `systematic-debugging` | Depuración en cuatro fases hasta la causa raíz | Un bug sobrevive dos intentos | Manual | 2 | Tercero (Superpowers): copia fijada |

Para Java y Spring Boot no hay un módulo con respaldo sólido: si aparece una fricción real, se crea uno propio con `skill-creator`.

## Cómo se instala

**Oficiales del marketplace de Anthropic.** En PowerShell, en la raíz del proyecto:

```powershell
claude plugin install frontend-design@claude-plugins-official --scope project
claude plugin install security-guidance@claude-plugins-official --scope project
```

`--scope project` guarda la activación en `.claude/settings.json`, así que queda en el repo y entra en el PR. Después, `/exit` y `claude` para cargarlo; `/plugin` lo muestra como instalado. Si un nombre no aparece, búscalo en `/plugin` (pestaña Discover): el catálogo oficial cambia.

**`webapp-testing`.** Es de Anthropic, pero vive en el repositorio `anthropics/skills`, cuyo paquete instala además otras skills que no necesitas. Búscala primero en `/plugin`; si no aparece sola, copia solo su carpeta a `.claude/skills/webapp-testing/` siguiendo la política de terceros (con su `LICENSE` y un `ORIGEN.md`).

**Herramientas (axe-core, Semgrep).** Se agregan como compuerta en `GATES` de `scripts/check` y como dependencia del proyecto. No son skills.

## Política de terceros

Una skill corre con tus permisos: shell, archivos y credenciales. Salvo los plugins oficiales de Anthropic, ningún módulo se instala directo desde su repositorio:

1. **Origen:** primero empresas con reputación en el tema y autores reconocidos; el resto, solo con una razón fuerte.
2. **Lectura completa** de `SKILL.md`, sus referencias, scripts y hooks. Se descarta si descarga instrucciones o código al ejecutarse, lee `.env` o credenciales, usa la red sin justificación, pide instalar algo fuera del proyecto o tiene código ofuscado.
3. **Licencia:** se prefieren las permisivas (MIT, Apache 2.0). La copia conserva su `LICENSE` en su propia carpeta. Si la licencia es Creative Commons con "compartir igual" (ShareAlike), la copia modificada conserva esa licencia dentro de su carpeta.
4. **Copia fijada** en `.claude/skills/<nombre>/` con un `ORIGEN.md`:

   ```markdown
   # Origen
   - Repositorio: [URL]
   - Commit: [hash completo]
   - Fecha de copia: [AAAA-MM-DD]
   - Licencia: [nombre]
   - Cambios locales: [qué se recortó o ajustó]
   ```

5. **Prueba** en dos o tres casos reales: uno en que debe activarse y otro en que no.
6. **Actualización manual,** nunca automática: diff contra la versión nueva y se repiten los pasos 2 a 5.
7. **Retiro** si no se usó en dos proyectos o si Claude Code integró una alternativa.

Cuando exista el primer módulo copiado o propio, `taller` pasa a tener su propio marketplace (ver el documento de benchmarking, sección 8).
