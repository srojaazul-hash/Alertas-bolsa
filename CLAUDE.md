# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## ⚡ Estado actual (2026-12-30, desplegado en la VM)

El sistema se rehízo entero en diciembre de 2026 (**v2**). El código v1 está en el tag local
`v1-scoring` y sus specs en `docs/archivo_v1/`. **No reintroducir nada de la v1 sin leer por qué se quitó**
(`scoring_rules.md` §1).

| Fase | Estado | Qué falta |
|---|---|---|
| **1** Framework | ✅ | — |
| **1.5** Fuentes y precisión | 🟡 En la VM desde el 2026-12-30 | 2 semanas de observación y etiquetar |
| **2** Cobre | 🟡 Funciona en modo `silencio` (registra, no envía correo) | Validar y añadirlo a `ALERT_ASSETS` |
| **3** Analista | 🟡 Motor de reglas activo; Gemini listo pero apagado | Probar `LLM_MODE=shadow` con la clave real |
| **4** Paper trading | 🟡 Simulador local en SQLite | Alpaca, cuando el propietario cree la cuenta |
| **5** Métricas | 🟡 Panel (`run informe`) | ≥30 operaciones cerradas |
| **6** Optimización | ⏳ | Datos reales |

### Qué se sabe medido (2026-12-30)

| Medida | v1 | v2 |
|---|---|---|
| Titulares usados para ajustar (cobalto) | 8 de 123 | 127 de 130 |
| **Recall por titular, titulares no vistos** | 0 de 18 | **cobalto 59%, cobre 32%** |
| **Recall por evento, 12 hechos conocidos** | — | **cobalto 5/5, cobre 5/7** (7/7 tras corregir) |
| Ruido entre señales de alerta (≥40), cobalto | — | 0 de 15 |

- El recall por titular de las reglas **se queda en ~55–60% con titulares nuevos** por mucho vocabulario que
  se añada: cada ampliación sube el conjunto usado para ajustar (80–98%), no el siguiente. Más
  vocabulario no es el camino; el LLM extractor sí puede serlo.
- Se detectan los eventos porque cada hecho importante genera muchos titulares.
- **No hay ventaja de mercado demostrada.** `docs/estudio_eventos.md`: los valores de EE. UU. no reaccionan al
  veto de forma distinguible del azar. En el ensayo con alertas simuladas, 8 operaciones dieron −78 sobre 100.000.
- La tasa de falsas alarmas en producción **no está medida**: el corpus se eligió por consulta.

### Lo que toca ahora

1. **Observar el cron** con `run estado`. Primer ciclo manual correcto: 505 artículos, 67 señales, 2 correos,
   51 de 54 fuentes (detalle en `data_sources.md`).
2. **Etiquetar** unos 20 artículos por semana con `run etiquetar`. Sin etiquetas no hay precisión.
3. Hacia el 2027-01-13, `run evaluar`: con ruido <30% entre alertas, cerrar la 1.5 y sacar cobre de `silencio`.
4. `LLM_MODE=shadow` y comparar con las etiquetas. Solo pasa a `on` si mejora a las reglas.

## Desplegar cambios en la VM

El cron actual (`python3 -m assets.cobalt.main`) sigue valiendo: redirige a `run ciclo`. Requiere Python ≥ 3.9.

```bash
cd ~/cobalt-alert && git pull && venv/bin/pip install -r requirements.txt
cd archivos_codigo && ../venv/bin/python3 -m unittest discover -s tests -t .
../venv/bin/python3 -m run correo-prueba     # comprueba el SMTP
../venv/bin/python3 -m run ciclo             # el primero avisa de eventos ya en curso
../venv/bin/python3 -m run estado
```

`state.json` ya no se usa; la memoria está en `data/alertas.db`. Para volver atrás: `git checkout 1ab4bbe`.

## Fuentes de verdad

| Archivo | Papel |
|---|---|
| `Hoja de ruta publica.md` | **Estratégico**: qué, en qué orden y por qué. Gana si contradice a este |
| `scoring_rules.md` | **Spec del modelo**. Se cambia antes que el código |
| `data_sources.md` | Por qué están y no están las fuentes |
| `docs/generado/{cobalt,copper}.md` | Tablas sacadas del código. No editar: `run docs` |
| `docs/estudio_eventos.md` | Reacción del mercado a hechos conocidos. `run estudio` |
| `bitacora_desarrollo.md`, `Hoja de ruta proyecto.md` | Privados del propietario (gitignored) |

## Comandos (desde `archivos_codigo/`)

```bash
python -m run ciclo            # lo que ejecuta el cron
python -m run estado           # eventos abiertos, ejecuciones y fuentes caídas
python -m run etiquetar 20     # marcar artículos: aprieta / alivia / contexto / ruido
python -m run evaluar [json]   # precisión y recall contra etiquetas
python -m run simular [json]   # qué alertas daría el modelo actual con lo guardado
python -m run informe          # panel HTML en data/informe.html
python -m run docs             # regenera docs/generado
python -m unittest discover -s tests -t .    # 93 tests, ~2 s, sin red ni correo
```

`ALERT_HOME=<carpeta>` separa datos y logs: úsalo para ensayar sin tocar la base real.

## Configuración (`.env` en la raíz, nunca versionado)

| Variable | Uso |
|---|---|
| `SMTP_HOST` `SMTP_PORT` `SMTP_USER` `SMTP_PASS` `ALERT_TO` | Correo |
| `GNEWS_KEY` `NEWSAPI_KEY` | Opcionales; sin clave no se consultan |
| `BOT_EMAIL` | Contacto en el User-Agent |
| `ASSETS` | Minerales que se procesan (defecto: todos) |
| `ALERT_ASSETS` | Minerales que envían correo (defecto: `cobalt`) |
| `ALERT_WORKERS` | Dominios en paralelo (defecto 1; la VM tiene CPU compartida) |
| `LLM_MODE` | `off` (defecto), `shadow`, `on`. Requiere `GEMINI_API_KEY` y `google-genai` |
| `LLM_MAX_PER_DAY` `LLM_MODEL` | Límite propio (80) y modelo |

## Arquitectura

```
fuentes → artículos → señal → evento → alerta → análisis → papel → correo / panel
          (SQLite)   (0–100)  (persiste)
```

| Módulo de `framework/` | Qué hace |
|---|---|
| `text`, `detect` | Texto normalizado; de un artículo a una señal con categoría, zona, dirección y severidad |
| `events` | Une señales en eventos que viven entre ejecuciones; confianza, decaimiento, fases, decisión de alertar |
| `sources`, `pipeline` | Descarga, deduplicación e ingesta |
| `cycle` | Orden del ciclo. Lo secundario (precios, analista, papel) nunca bloquea una alerta |
| `notifier` | Correo por evento, reintentos y resumen de los lunes |
| `prices`, `outcomes` | Cierres diarios y retornos en exceso sin mirar al futuro |
| `analyst`, `llm`, `paper` | JSON del analista, Gemini opcional, cartera simulada |
| `replay`, `report`, `docs` | Medir, enseñar y documentar |
| `store`, `models`, `settings` | SQLite, tipos y configuración |

`assets/common.py` tiene lo compartido (categorías, zonas, reglas, credibilidad). `assets/<mineral>/dictionary.py`
solo declara lo que lo distingue. **Mineral nuevo** = un diccionario y una línea en `assets/__init__.py`.

### Invariantes

- **Un evento único confirmado alerta por sí solo.** Es el fallo que motivó la v2 (`EventosConocidos` en los tests).
- **Matching siempre por palabra completa**, vía `framework/text.py`. Nunca `in` ni `.find()`.
- **Toda señal tiene dirección.** Un alivio no es una alarma con menos puntos.
- Zonas y términos nuevos tienen que ser inequívocos ("beni", "cfm" y "lifted" ya dieron problemas).
- Cuerpo de página: solo `<p>` (`extract_article_text`). Nunca la página entera.
- Precio de entrada: siempre un cierre posterior a la alerta, con el horario de su bolsa.
- Umbrales y reglas de papel no se tocan para "ver algo". Si falta un evento, buscar qué factor lo hundió.
- Al medir recall, **etiquetar antes de pasar el detector**. Un conjunto que ya sirvió para ajustar no vuelve a
  dar una cifra limpia.
- `data/` no se versiona: contiene textos de terceros.

## Operational constraints (MUST follow — applies to all Claude sessions)

These are absolute rules for any Claude instance working on this repo. Do not break them, do not negotiate them.

### Secret handling
- **Never** commit, push, copy, log, paste, transmit, or otherwise expose the **value** of any secret stored in `.env` (`GEMINI_API_KEY`, `SMTP_PASS`, `ACLED_KEY`, etc.). Reading the **variable name** for diagnostic purposes is fine (e.g., `grep -oE "^[A-Z_]+="`); reading or showing the **value** is not.
- `.env` files are excluded by `.gitignore`. Never `git add` or `git commit` them, not even by accident or "just this once".
- If the user asks you to inspect a `.env`, only confirm presence/absence of expected variables. Never echo the value back.

### Cost authorization
- **No paid actions without explicit user authorization.** Anything that may incur a cost — paid API tiers, enabling billing on a cloud project, paid model upgrades, paid plugins/services, anything that exits a free tier — must be flagged to the user in advance with an estimated cost, and only proceed after the user explicitly says yes.
- Default to free-tier alternatives whenever possible (e.g., `gemini-1.5-flash` over paid models; Google AI Studio free quota over billed Google Cloud).
- If a free option is being exhausted or hits quota, **stop and notify the user** rather than silently failing over to a paid path.

## Working principles

Practical patterns refined through many sessions. Follow them by default; deviate only with explicit user instruction.

### Project execution
- **End-to-end feo antes que parte perfecta.** Don't optimize an individual component until the full flow works, even if poorly. The Hoja de ruta enforces this with phased ordering.
- **One logical change per commit.** Different conceptual changes go in separate commits, even if they touch the same file. Easier to revert and bisect.
- **Test before pushing.** From `archivos_codigo/`: `python -m unittest discover -s tests -t .`. If detection changed, also run `python -m run evaluar` before and after.
- **Document the why, not the what.** In-line comments should explain the *reasoning* behind a fix or design decision, not restate what the code does. The git commit message captures the *what*; the comment captures *why future-Claude shouldn't undo this*.

### Bug fixes
- **One synthetic test per fix.** Every bug fixed must be covered by a test case that would detect it if it reappears. This is non-negotiable. Rewrite real headlines in your own words: third-party text is never versioned.
- **Use the "dame explicación Pro" format** for non-trivial fixes (see Trigger phrases below). It forces structured reasoning before applying changes.

### Commits
- **Never add `Co-Authored-By: Claude` (or any form of self-coauthorship) to commits or PRs in this project.** Permanent project policy. Applies to every branch, every commit, every push.
- Commit message in Spanish or English, but consistent within a single message.
- Body should describe: problem, solution, validation outcome (e.g., "9/9 tests pass, signed_sum=+1.22 confirms expected sign inversion").

### Working pace
- When uncertain about user intent or scope, **ask** rather than guess. The Hoja de ruta defines priorities; if a request seems to deviate, surface it.
- When iterating on something the user is testing manually (cron output, paper trading results), **wait for their report** before assuming success.

## Trigger phrases (canonical response formats)

These are user-defined phrases that demand a SPECIFIC response structure. When the user uses one of these phrases — verbatim or near-verbatim — the response MUST follow the documented format exactly, in order, with all sections present, using clear headings or numbered blocks (never paragraph walls).

### "dame explicación Pro"

Used primarily when a code error or design flaw has been identified and needs full explanation before fixing. The response MUST contain these nine sections, in this exact order:

**1. Dónde está el fallo**
Identify the specific location (function name, file, line range, structural issue) and name the problem in one phrase.
Example: *"La función `score_article` está duplicada entre las líneas 1011 y 1280."*

**2. Qué pasa con cada error**
Explain the technical nature of the problem. What does the broken code actually do internally? Why is it broken? Use code references where they help.
Example: *"Python al cargar el módulo retiene solo la segunda definición, sobrescribiendo la primera; las dos versiones difieren en cómo aplican el factor de credibilidad."*

**3. Qué errores causa**
Describe the OBSERVABLE consequences in the running system — la manifestación concreta del bug, no la teoría. Qué artículos puntúan mal, qué alertas se disparan o pierden, qué números salen inflados, etc.
Example: *"Las noticias de Reuters están aplicando credibilidad 0.70 (fallback) en lugar de 1.00, infrapuntuando sistemáticamente las fuentes tier 1."*

**4. Cuál es la solución**
Propose the precise code change. Function-level o line-level si aplica. Indicar qué se añade, qué se elimina, qué se modifica.
Example: *"Borrar la segunda definición de `score_article` (líneas 1240–1280) y conservar la primera, que es la que respeta la spec."*

**5. Esfuerzo estimado**
Cuantifica el tamaño y complejidad de la solución propuesta. Sirve para decidir si arreglarlo "ahora" o "luego", o si conviene meterlo en un commit aparte por seguridad.
Formato: nº de líneas/archivos tocados + rating (trivial / medio / complejo) + tiempo aproximado.
Example: *"2 líneas en una sola función · trivial · ~30 segundos."* o *"Refactor de scoring core, 4 funciones, posible regresión · complejo · ~30 minutos + sesión de validación."*

**6. Riesgo del cambio**
Probabilidad de que el fix rompa algo más en el sistema. Sirve para decidir estrategia de testing y momento de despliegue (ej. no mergear un cambio alto-riesgo justo antes de una ejecución del cron).
Formato: nivel (bajo / medio / alto) + descripción del peor escenario posible + qué validar antes de pushear.
Example: *"Bajo — solo afecta la rama Path A de Gemini, no toca scoring keyword ni agregación. Validar con la suite antes de push."* o *"Alto — modifica la fórmula de `score_bruto`, podría desplazar todos los umbrales del sistema. Validar contra `state.json` histórico antes de pushear y vigilar el primer cron tras el merge."*

**7. Cómo verificar que el fix funciona**
Comando concreto o procedimiento manual para confirmar que el bug está resuelto y que no aparecieron regresiones. Aprovechar la suite y `run evaluar` cuando aplique.
Example: *"Ejecutar `cd archivos_codigo && python3 -m unittest discover -s tests -t .` y verificar que el Path A del artículo 2 (chocolatería) sigue devolviendo NO. Si devuelve YES, el fix introdujo una regresión."*

**8. Prioridad recomendada**
Sugerencia de cuándo aplicar el fix relativa a otros pendientes.
Formato: 🔴 inmediato / 🟠 esta sesión / 🟡 esta semana / ⚪ backlog. Justificación breve.
Example: *"🔴 inmediato — el bug está corrompiendo el scoring de cada ejecución del cron; cada hora perdida son alertas reales que pueden estar fallando o disparando mal."*

**9. Mejoras en el análisis**
Describe how the system's analysis improves after the fix. Be concrete: qué tipo de artículos ahora puntúan correctamente, qué falsos positivos desaparecen, qué señales se amplifican, qué umbrales se vuelven a respetar.
Example: *"Tras el fix, los artículos de Reuters volverán a tener su peso real (×1.00 en lugar de ×0.70), recuperando aprox. un 43% del score de las disrupciones detectadas por estas fuentes."*
