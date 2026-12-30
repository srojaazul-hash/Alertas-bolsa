# 🗺️ HOJA DE RUTA — Sistema multi-asset

> Roadmap estratégico del proyecto. Versión pública (versionada en Git).
> Última revisión: 2026-12-30

---

## 🎯 Visión del proyecto

Sistema **multi-asset de alerta temprana sobre materias primas** con capa de analista LLM y validación por paper trading. La primera implementación (cobalto) está operativa y sirve como arquitectura de referencia.

**Meta final**: framework generalizable donde añadir un asset nuevo (cobre, litio, petróleo…) requiera solo cambiar el diccionario y la lista de fuentes — no reescribir la pipeline de scoring. El sistema alimenta eventos estructurados a un analista LLM que produce razonamiento auditable (factores, escenarios, riesgos) en JSON, que luego dirige paper trading automatizado vía Alpaca para medir performance objetivamente.

**Sin asunción de alpha desde el día 1.** El sistema se valida empíricamente mediante paper trading antes de cualquier consideración de capital real.

---

## 🏗️ Arquitectura

```
[Fuentes RSS/API, comunes a todos los minerales]
        ↓
[Detector: señal con zona, dirección y severidad]  ←  LLM extractor (opcional)
        ↓
[Eventos persistentes en SQLite]
        ↓
[Alerta por evento]  →  correo
        ↓
[Analista — razonamiento estructurado JSON]
        ↓
[Paper trading]  →  [Panel de métricas]
```

**Principio núcleo**: el analista LLM NO toma decisiones ciegas. Emite **razonamiento estructurado** (factores alcistas, factores bajistas, escenarios, probabilidades, riesgos). La decisión final combina ese razonamiento con reglas explícitas, lo que hace al sistema **auditable, debuggable y aprendible**.

---

## 📊 Estado del proyecto (2026-12-30)

El circuito completo existe de punta a punta: noticia → evento → alerta → análisis → operación simulada →
panel. **En la VM desde el 2026-12-30**, con un primer ciclo correcto. Cifras y cómo se midieron: `CLAUDE.md`.

| Fase | Código | Validación |
|---|---|---|
| 1 Framework | ✅ | ✅ |
| 1.5 Fuentes y precisión | ✅ rehecho (v2) | ⏳ 2 semanas en la VM y etiquetas |
| 2 Cobre | ✅ en silencio | ⏳ igual |
| 3 Analista | ✅ reglas · Gemini sin probar con clave real | ⏳ modo sombra |
| 4 Paper trading | ✅ simulador local · ⏳ Alpaca | ⏳ |
| 5 Métricas | ✅ panel | ⏳ ≥30 operaciones |

### ❌ Pendiente, por orden
1. ~~Desplegar en la VM y comprobar Google News desde GCP~~ ✅ 2026-12-30: responden las 10 búsquedas
2. Etiquetar ~20 artículos por semana; hacia el 2027-01-13, medir la precisión real ← siguiente paso
3. Cerrar 1.5 y sacar cobre de `silencio`
4. `LLM_MODE=shadow`: ¿mejora el extractor a las reglas? Las reglas tienen techo (~55–60% por titular nuevo)
5. Alpaca, si se quiere un bróker externo (el simulador ya aplica las mismas reglas)

---

## 🛣️ Roadmap por fases

**Regla de oro**: NO saltarse fases. End-to-end feo > parte perfecta.

---

### FASE 1 — Extraer framework como librería  *(estimado: 1-2 semanas)*

**Objetivo**: añadir un nuevo asset = cambiar UN diccionario, no copiar 1000 líneas.

**Por qué primero**: construir el segundo asset sin esta extracción genera dos copias divergentes del scorer en un mes.

**Estructura actual**: ver `CLAUDE.md`. La original (monolito, `scoring.py`, `aggregator.py`) está en el tag `v1-scoring`.

**Estado: ✅ COMPLETADA (2026-05-17)**. Ver Notas/insights al final del documento para detalle.

**Tareas concretas**:
- [x] Crear estructura `archivos_codigo/framework/` y `archivos_codigo/assets/cobalt/`
- [x] Extraer cada función genérica al módulo correspondiente
- [x] Mover todo lo cobalto-específico a `archivos_codigo/assets/cobalt/dictionary.py`
- [x] `archivos_codigo/assets/cobalt/main.py` solo importa del framework y del dictionary; cero lógica propia
- [x] Ejecutar desde `archivos_codigo/`: `COBALT_TEST_MODE=1 COBALT_TEST_NO_GEMINI=1 python -m assets.cobalt.main` → 10/10 tests pasan (era 9, se añadió #10 para gap militar deployment)
- [x] Cron en VM apunta al nuevo entry point

**Criterio de éxito (cumplido)**: añadir un asset nuevo cuesta < 1 día de trabajo (solo escribir su diccionario y URLs).

---

### FASE 1.5 — Saneamiento del pipeline de fuentes  *(estimado: 4-8h)*

**Estado: 🟡 REHECHA y desplegada el 2026-12-30; en observación.** Las tareas abiertas de octubre y diciembre no se arreglaron una a una: se sustituyó el modelo que las causaba.

**Objetivo**: tener al menos 3 fuentes cobalto-específicas activas que entreguen contenido relevante de forma consistente. Sin esto, Fase 2-5 construyen sobre datos vacíos.

**Por qué surgió esta fase (audit 2026-05-17)**: Auditoría sistemática de las 25 fuentes RSS reveló:
- **13 fuentes confirmadamente rotas** (HTTP error, feed inválido, dominio bloqueado, Google News RSS muerto)
- **121-145 artículos en 48h**, de los cuales **solo 1 menciona "cobalt"** (0.7%)
- **0 hits en producción** durante varios días consecutivos — comportamiento correcto del scoring sobre input de basura
- Bug descubierto y corregido: las fuentes DEGRADED nunca se reintentaban (commit independiente)

**Hallazgos específicos sobre fuentes muertas**:
- `mining.com` bloquea con HTTP 403 toda la IP de GCP (AWS WAF) — no recuperable client-side
- Google News RSS devuelve vacío para búsquedas que antes funcionaban (Google restringe desde 2024)
- Varias fuentes "Tier 1" del config original (Northern Miner, IM Mining, Energy Storage News) responden HTTP 200 pero con 0 entradas o feed malformado

**Tareas concretas**:
- [x] Limpieza del config: eliminar 6 fuentes confirmadamente rotas, renombrar 3 con nombres engañosos (commit `cc5b54c`)
- [x] Fix del bug DEGRADED-forever en `framework/state.py` (commit `865cf7e`)
- [x] Audit con curl de fuentes sospechosas hecho → +9 fuentes nuevas añadidas (commit `61f1c8e`), 2 descartadas tras forensic audit con feedparser (commit `01fc186`)
- [x] Investigación de fuentes cobalto-específicas terminada con esta decisión: las realmente cobalto-específicas (Argus, Benchmark, S&P, Fastmarkets) son TODAS paywalled. Las accesibles vía RSS gratuito no cubren cobalto con suficiente frecuencia para 48h. **Pivote**: integrar APIs de noticias (NewsAPI + GNews) en lugar de seguir buscando más RSS
- [x] **Integración NewsAPI.org** completa: fetcher genérico en `framework/sources.py`, 3 queries cobalto-específicas, `full_text=True` para superar truncado de 200ch (commits `af5ddff` + `f0f662a`)
- [x] **Integración GNews.io** completa: análoga a NewsAPI pero **real-time**, sleep 2s entre queries por rate limit del free tier (commits `3e4e94e` + `faf7d2e`)
- [x] **Fix anchor oilprice**: GAP=4/10 anchors perdidos por summary corto → `full_text=True` en RSS source (commit `0cedb78`)
- [x] **Gap militar deployment** en GEO-CONFLICT: +20 keywords EN/FR/ES/PT + test sintético #10 (commit `bbcb922`)
- [x] **Observabilidad de hits**: log INFO por artículo con keyword/categoría/score/geo (commit `83e1466`)
- [x] **URL normalization** para dedup cross-API: `_normalize_url` + 9 tests sintéticos (commit `da7512a`)
- [x] **Fix logging de tests**: `COBALT_TEST_MODE=1` ya NO escribe al `scorer.log` de producción (commit `e3ac092`)
- [x] **Observación del cron** (may–oct): hecha. Resultado: ~90% de los hits eran falsos positivos. Detalle de causas en Notas/insights
- [x] **Fix word boundary en keywords** — `port strike` matcheaba dentro de "transport strike", `coup` en "couple", etc. (commit `854ceb2`, tests WB 8)
- [x] **Fix word boundary en geo y ancla** — `beni` (DRC) matcheaba dentro de "benin" (commit `8a4131e`, tests GB 1-5)
- [x] **Quitar términos geo que colisionan como palabra entera** — `beni` ("Beni Halba", Sudán) y `cfm` (caudal de aire) (commit `c663283`, tests GB 6-7)
- [x] **Fix boilerplate en `full_text`** — se extraían barras laterales de "relacionadas"; africanews metía "DRC Ebola outbreak" en todas sus páginas → GEO-01 falso en casi todo. Ahora solo `<p>` (commit `29500d9`, tests AE 5)
- [x] **Medir el ruido tras el fix de boilerplate** (audit 2026-12-02, 24 runs, 15 hits): 60% FP (era ~90%). Detalle en Notas/insights
- [x] **`armed conflict` genérico**: ya no hace falta exigir contexto. Pesa según la zona y la relevancia, y sigue registrado aunque no alerte
- [x] **`kasumbalesa`** es zona, no evento: solo cuenta junto a cierre, colas o corte
- [x] **Falso negativo de eventos únicos**: eventos persistentes con score propio. Una agencia basta para alertar (12 de 12 hechos conocidos en simulación)
- [x] **Credibilidad**: tabla por medio original; los desconocidos valen 0,55 y sí cuentan para confirmar
- [x] **Reuters ausente**: entra por la búsqueda de Google News. Nunca se supo por qué NewsAPI no lo trajo
- [x] **Fuentes muertas** retiradas (`data_sources.md`)
- [x] **Keywords genéricos**: sustituidos por reglas de proximidad con zona y relevancia graduales
- [x] **Una señal por artículo** y mineral, y fuentes independientes contadas por evento
- [x] **Correo reescrito**: evidencia, factores del score y qué lo invalidaría. Sin ventanas de entrada
- [ ] **Activar Gemini** cuando `shadow` demuestre sobre etiquetas que mejora a las reglas
- [x] **Dedup por similitud de titular** entre medios
- [x] No hace falta cambiar de VM: Google News funciona desde GCP

**Criterio de éxito** (revisado 2026-12-30; antes "≥1 hit/día", que se cumplía con puro ruido):
- [x] Un hecho único confirmado alerta por sí solo
- [ ] 2 semanas en la VM con ≥80% de las fuentes sin fallos seguidos
- [ ] ≥100 artículos etiquetados de producción, con <30% de ruido entre las señales de alerta

**Anti-patrón a evitar**: investigar fuentes durante semanas sin avanzar al siguiente paso. Si tras 8h de research no se han encontrado ≥3 fuentes nuevas viables, **bajar el estándar** (aceptar fuentes con cobertura cobalto incidental pero alto volumen, como Reuters business general) y avanzar — siempre se pueden refinar después con paper trading real (Fase 6).

---

### FASE 2 — Segundo asset: COBRE  *(estimado: 1 semana)*

**Por qué cobre específicamente**:
- Mercado más líquido que cobalto → menor riesgo de proxy disfuncional en paper trading
- Hay futuros (CME) y ETFs (COPX) → instrumentos operables disponibles
- Misma geografía base que cobalto (Chile, Perú, DRC, Zambia) → mucha estructura geo reutilizable
- Correlación cobre/cobalto → tu sistema cobalto ya te informa parcialmente del cobre

**Tareas concretas**:
- [x] `assets/copper/dictionary.py`: exposición por zona, reglas e instrumentos propios
- [x] Fuentes: 30 medios comunes + 5 búsquedas propias
- [x] Sin `main.py` propio: un solo ciclo para todos los minerales
- [x] El cron actual ya procesa el cobre
- [ ] Validar en la VM y pasar a `ALERT_ASSETS=cobalt,copper`

**Criterio de éxito**: sistema corre para cobre sin errores y produce ≥ 3 alertas de ejemplo en primera semana.

---

### FASE 3 — Analista LLM con razonamiento estructurado  *(estimado: 1-2 semanas)*

**Objetivo crítico**: el analista NO es una caja negra que dice "compra X". Emite razonamiento auditable.

**Inputs al analista por evento**:
- Lista de hits del último run (scoring, geo, keyword, fecha)
- JSON acumulativo: historial de eventos relacionados últimos 30 días
- Snapshot de precios actuales (LME, ETFs relevantes)
- Posiciones actuales en paper trading

**Output JSON forzado (Gemini structured output)**:
```json
{
  "evento_detectado": "string corto descriptivo",
  "categoria_evento": "supply_disruption | demand_surge | regulatory | geopolitical | weather",
  "asset_principal": "cobalt | copper | …",
  "horizonte_estimado": "dias | semanas | meses",
  "probabilidad_materializacion": 0.0,
  "factores_alcistas": [{"factor": "string", "peso": 0.0}],
  "factores_bajistas": [{"factor": "string", "peso": 0.0}],
  "escenarios": [
    {"nombre": "base", "probabilidad": 0.6, "implicacion": "string"},
    {"nombre": "alcista", "probabilidad": 0.25, "implicacion": "string"},
    {"nombre": "bajista", "probabilidad": 0.15, "implicacion": "string"}
  ],
  "activos_afectados": [
    {"ticker": "LIT", "direccion": "alcista", "conviccion": 0.0, "razon": "string"}
  ],
  "riesgos_clave": ["string"],
  "necesita_seguimiento": true,
  "que_invalidaria_esta_lectura": "string"
}
```

**Tareas concretas**:
- [x] Esquema JSON con validador propio (`framework/analyst.py`; Pydantic sobraba)
- [x] Analista de reglas, determinista, con el mismo JSON
- [x] La memoria son los eventos en SQLite
- [x] Cada alerta genera su análisis
- [x] Entrada y salida completas guardadas en la tabla `analyses`
- [ ] Probar Gemini con clave real en modo `shadow`

**Anti-patrón**: NUNCA usar Gemini en modo conversacional libre. SIEMPRE `response_schema`. SIEMPRE estructura forzada.

**Criterio de éxito**: mismo input dos veces → outputs con estructura idéntica y razonamiento coherente (los LLMs tienen variabilidad — buscamos coherencia, no identidad).

---

### FASE 4 — Paper trading mínimo viable  *(estimado: 1 semana)*

**Plataforma**: **Alpaca** (https://alpaca.markets/)
- Free tier: paper trading ilimitado
- API moderna, Python SDK bien documentado
- US stocks + crypto (cubre LIT, REMX, COPX, mining stocks)

**Tareas concretas**:
- [ ] Cuenta Alpaca y claves (solo puede hacerlo el propietario)
- [x] `framework/paper.py`, simulador local en vez de Alpaca:
  - Lea el output JSON del analista
  - Aplique **reglas claras de sizing** (max 5% capital por trade, escritas en código)
  - Ejecute órdenes en Alpaca paper
  - Registre cada operación con: timestamp, ticker, dirección, sizing, razón, JSON del analista que la motivó
- [x] Reglas de salida, en código:
  - Stop loss: -5% por trade
  - Take profit: +10% por trade
  - Tiempo máximo: 30 días por posición
- [x] Cada operación enlaza con su análisis, alerta y evento
- [x] Añadido: máximo 25% invertido, sin valores con vaivén diario >3%, salida si el evento gira

**Anti-patrones**:
- ❌ Operar sin stop loss
- ❌ Sizing arbitrario "según feeling"
- ❌ Cambiar reglas a mitad

**Criterio de éxito**: loop completo end-to-end funcionando, aunque pierda dinero virtual al principio.

---

### FASE 5 — Métricas y observabilidad  *(estimado: 1 semana)*

**Las tres preguntas críticas a poder responder**:

#### 1. Latencia signal → orden
Cuánto tarda el sistema desde que la noticia se publica hasta que se ejecuta la operación.
- ✅ < 1h → en el juego
- ⚠️ 1-4h → marginal, mejorable
- ❌ > 4h → demasiado lento para event-driven

#### 2. Consistencia del analista LLM
¿El mismo input produce outputs coherentes?
- Test: enviar 10× el mismo conjunto de hits, medir varianza de factores principales
- ✅ varianza < 20%
- ⚠️ 20-50%
- ❌ > 50% → prompt mal diseñado, requiere rediseño

#### 3. Performance paper trading
Win rate, Sharpe, drawdown.
- Necesitas ≥ 30 operaciones para que la muestra empiece a ser informativa

**Tareas concretas**:
- [x] Panel HTML (`python -m run informe`)
- [x] Tabla de operaciones
- [x] Tabla de eventos y de qué hizo el mercado tras cada alerta
- [x] Curva de capital y caída máxima. La distribución de resultados, cuando haya ≥30 operaciones
- [ ] Test de consistencia automático (mismo input 10×/semana)

---

### FASE 6 — Optimización con datos reales  *(continua)*

Una vez las fases 1-5 estén funcionando, AHORA optimizar con datos reales, no con conjeturas.

**NO optimizar nada antes de tener métricas.**

Ciclo de mejora:
1. Mirar métricas → 2. Identificar cuello de botella → 3. Hipótesis de mejora → 4. Implementar → 5. Comparar pre/post → 6. Repetir

---

## 🧭 Principios de diseño (no negociables)

1. **End-to-end feo antes que parte perfecta.** No optimizar cobalto hasta tener el loop completo.
2. **Auditable > Inteligente.** Una IA que decide sin que entiendas el porqué es peor que un script mediocre pero explicable.
3. **Free tier hasta demostrar lo contrario.** Cada upgrade pagado debe justificarse con métricas.
4. **Paper trading es la verdad.** No "creo que funcionaría". Mide.
5. **El analista LLM no inventa datos.** Solo razona sobre los datos que le das. Si Gemini empieza a citar precios o eventos que no le pasaste, recorta el contexto.
6. **Reglas de sizing y stop antes de operar.** Sin excepción.
7. **Cada operación trazable al evento que la causó.** Si no, no puedes aprender.

---

## 📈 Métricas a vigilar (review semanal)

| Métrica | ✅ Bueno | ❌ Mal | Cómo medir |
|---|---|---|---|
| Latencia signal → orden | < 1h | > 4h | `run informe` |
| Precisión de las alertas | > 70% | < 50% | `run evaluar` con etiquetas |
| Llamadas LLM/día | < `LLM_MAX_PER_DAY` | cuota agotada | tabla `llm_calls` |
| Consistencia analista | varianza < 20% | > 50% | test 10×/sem mismo input |
| Win rate paper | > 45% | < 30% | trades cerrados |
| Sharpe simulado | > 0.5 | < 0 | equity curve |
| Drawdown máximo | < 15% | > 30% | equity curve |

---

## 🚫 Anti-patrones a evitar

1. **Pulir cobalto eternamente.** Ya está suficientemente bueno. Pasarse a cobre cuanto antes.
2. **Añadir features antes del loop completo.** Si el end-to-end no funciona, una feature más no lo arregla.
3. **Decisiones del analista sin trazabilidad.** Cada operación debe rastrearse al evento. Si no, no puedes aprender.
4. **Sizing variable según "feeling".** Reglas definidas una vez, no se tocan.
5. **Operar con dinero real antes de 3+ meses de paper positivo.** No.
6. **Buscar la perfección del prompt antes de tener métricas.** Iterás más rápido con datos.
7. **Confundir actividad con progreso.** Commits diarios ≠ progreso si no avanzan en el roadmap.

---

## 🛠️ Recursos

### Documentación
- Gemini structured output: https://ai.google.dev/gemini-api/docs/structured-output
- Alpaca paper trading: https://alpaca.markets/docs/trading/paper-trading/
- LME cobalto: https://www.lme.com/Metals/EV/Cobalt
- LME cobre: https://www.lme.com/Metals/Non-ferrous/Copper
- Cobalt Institute: https://www.cobaltinstitute.org/

### Cuentas free tier
- ✅ Google AI Studio: aistudio.google.com/apikey
- ❌ ACLED: retirada (ver `data_sources.md`)
- ✅ NewsAPI.org: newsapi.org (100 req/día, delay 24h)
- ✅ GNews.io: gnews.io (100 req/día, real-time)
- ⏳ Alpaca: alpaca.markets/signup (Fase 4)
- ✅ GitHub
- ✅ GCP

---

## 📅 Tracking de progreso

La lista duplicada que había aquí se desincronizaba. **Las casillas de cada fase, arriba, son las únicas.**

---

## 📝 Notas / insights acumulados

> Espacio libre para aprendizajes a medida que el proyecto avanza. Datado.

- **2026-05-16**: Auditoría `score_article` completada (6/6 puntos). Tests de regresión cubren todos los fixes. Framework listo para empezar Fase 1.
- **2026-05-17**: Fase 1 ejecutada. `main_scorer.py` (2256 líneas, monolito) extraído en `archivos_codigo/framework/` (genérico, ~1037 líneas) + `archivos_codigo/assets/cobalt/` (datos + orquestador, ~1328 líneas) + `archivos_codigo/tests/synthetic_articles.py` (~355 líneas). `AssetConfig` dataclass encapsula los parámetros del asset; cada función del framework lo recibe en lugar de leer globals. 9/9 artículos sintéticos + 4/4 clusters pasan con los valores numéricos exactos del monolito (signed_sum=+1.22 para Art 9, SSC=23.40 para F3, etc.). Entry point nuevo: desde `archivos_codigo/`, `python -m assets.cobalt.main`. La carpeta original `archivos codigo` renombrada a `archivos_codigo` (sin espacio) para que sea un identificador Python válido; todo el código nuevo consolidado dentro. `main_scorer.py` movido a `archivos_codigo/legacy/` como referencia. Falta sincronizar cron en VM.
- **2026-05-17 (tarde)**: Auditoría del pipeline de fuentes en VM tras corte → 0 hits durante días. Hallazgo: el scoring no está roto, las fuentes sí. 13 de 25 fuentes confirmadamente rotas (mining.com bloqueada por AWS WAF a IPs de GCP, Google News RSS muerto sistémicamente desde 2024, varias mining specialty con feeds inválidos). Bug descubierto en `framework/state.py`: las fuentes DEGRADED nunca se reintentaban (saltadas indefinidamente). Cuatro commits: extracción Fase 1, reorg dentro de `archivos_codigo/`, fix DEGRADED-cooldown (con 4 tests sintéticos SH-1 a SH-4), cleanup de config (6 fuentes eliminadas, 3 renombradas porque "reuters_*" nunca fueron Reuters). Fase 1.5 añadida al roadmap: investigar y añadir ≥3 fuentes cobalto-específicas que funcionen en 2026.
- **2026-05-17/18 (sesión larga)**: Saneamiento completo de Fase 1.5. **+9 fuentes RSS** confirmadas tras curl-test desde IP de GCP (Cobalt Institute, Australian Mining, CNBC Commodities, Resource World, NS Energy, OilPrice, Investing.com, etc.) — 2 descartadas tras forensic audit con feedparser (cleantechnica publica <1/20 días, radio_okapi devuelve archivo histórico de 27 días). **Integración NewsAPI.org** como fetcher genérico (3 queries Boolean cobalto-específicas, free tier 100/día, delay 24h, full_text=True para superar truncado de 200ch). **Integración GNews.io** como segundo API en paralelo (real-time, 100 req/día separados, sleep 2s entre queries por rate limit per-segundo del free tier). **Observabilidad por hit** añadida: cada artículo que dispara genera log INFO con keyword/categoría/score/geo. **URL normalization** para dedup cross-API: `_normalize_url` strip query/fragment/www/slash, evita inflación de 50% en `aggregate_scores` cuando GNews día 1 + NewsAPI día 2 traen el mismo artículo con URLs ligeramente distintas. **Gap militar deployment** cubierto en GEO-CONFLICT (+20 keywords EN/FR/ES/PT, artículo sintético #10). **Fix logging**: COBALT_TEST_MODE=1 ahora solo escribe a consola, no contamina scorer.log de producción. Total **45 tests sintéticos** verdes. Primer hit real detectado en cron natural (artículo de protestas Kenia que disparó `port strike` LOG-PORT por incidental geo+keyword sin anchor — score 11.34, VERDE, no cruzó umbral — documentado como ejemplo del trade-off `requires_context=False`). **Decisiones rechazadas con explicación**: no relajar umbrales por motivación, no scraping directo de Google (ToS + bloqueo IP), no activar Gemini sin tráfico, no title similarity cross-run hasta tener datos reales. Estado: cron entrega 1-3 hits/run en condiciones favorables, observable end-to-end, listo para evaluación de 2-3 días naturales antes de pasar a Gemini activo.
- **2026-05-20 → 2026-06-02**: Con la observabilidad por hit activa se vio que el cron producía **~93% de falsos positivos** (15 hits, 14 FP en un run; SSC=24.48 sobre puro ruido). Causa 1: `score_article` buscaba keywords como substring → "port strike" dentro de "transport strike" (commit `854ceb2`). Causa 2: el mismo defecto en `detect_geo`/`has_anchor` → "beni" (DRC) dentro de "benin" etiquetaba GEO-01 (commit `8a4131e`).
- **2026-10-15**: Revisión de 4 meses sin trabajo activo (cron siguió corriendo). **6 emails de alerta** (jul–sep, 4 en NARANJA): de 36 eventos listados solo 3 eran cobalto-relevantes (RDC limita exportaciones de minerales; veto a exportación de cobre en RDC; Glencore $500M en Project Vault, mal etiquetado como `export ban`). **Ninguna alerta estaba justificada por señal real.** `score_history` (90 runs sep–oct): 40% con 0 hits, 18 runs en AMARILLO/NARANJA. Hits de la semana 8–15 oct: 28 de 32 FP. **Causa nueva confirmada en la VM**: `full_text` extraía la página entera; africanews incluye en todas sus páginas una lista de vídeos relacionados ("NEWS 01:12 DRC Ebola outbreak passes 9,000 cases"), así que Ceuta, Bruselas, Somalia o Libia heredaban GEO-01 (peso 1.80) y keywords ajenos (`flash flood` del vídeo de Nepal). Fix: extraer solo `<p>` (commit `29500d9`); la etiqueta `<article>` de africanews está vacía, así que no servía. También se quitaron `beni` y `cfm` de los términos geo (commit `c663283`). **Causa pendiente**: keywords genéricos con `requires_context=False` disparando en artículos reales pero no cobalto (golpes en el Sahel, guerra en Tigray). **Problemas de agregación detectados**: un artículo con 2 keywords cuenta como 2 señales; "fuentes independientes" se cuenta por categoría, no por evento (6 artículos no relacionados = "confirmación cruzada"). **Lección**: el criterio de éxito "≥1 hit/día" se cumplía con ruido → añadido "tasa de FP < 30%". El email sugiere ventanas de entrada con tickers concretos: no apto para decisiones hasta bajar el ruido. 65 tests sintéticos verdes.
- **2026-12-02**: Audit de 24 runs (25 nov → 2 dic, VM en `1ab4bbe`), 15 hits. **9 FP (60%, era ~90%)**: el fix de boilerplate funcionó. FP por keyword: `armed conflict` 4 (Liberia/ONU, zimbabuense en el ejército ruso, seguridad marítima en Mozambique, Sudán del Sur); `kasumbalesa` 3 (LOG-ROAD, 8.1; noticias de un interconector eléctrico Zambia-RDC — un topónimo usado como keyword de evento); `coup d'etat`/`military takeover` sin geo 2 (3.2–3.4, inofensivos). 1 dudoso: matanzas del ADF en el este de la RDC (`armed conflict`, 15.1). **5 señales reales, todas el mismo evento**: la RDC suspende/reimpone el veto a la exportación de cobalto (naturalnews, biztoc, northern_miner "Cobalt price jumps 33% ahead of Congo export ban", slashdot; `export ban`, GEO-01, 14.5–17.6). **Falso negativo grave**: ese evento nunca alertó (máx. SSC 19.69, SMC 22.59). Causa estructural en `aggregate_scores`: agrupa por (categoría, geo) y toma el mejor hit del cluster, así que un evento único vale como mucho su mejor hit. Techo de `export ban` en GEO-01: 5.0 × 1.80 × 2.3 × 1.0 = 20.7 → SSC 20.7 / SMC 24.8; con el bonus ×1.30 de 3 fuentes cred ≥0.80, SSC 26.9 / SMC 32.3. Un evento solo no alcanza nunca SSC≥31 ni SMC≥41; solo la regla combinada con bonus, y el bonus casi nunca se da porque cada run solo puntúa artículos nuevos. naturalnews/biztoc/slashdot no están en `SOURCE_CREDIBILITY` (0.70 por defecto, 0 para el bonus). **Lección**: el sistema alerta cuando coinciden muchas categorías (que es el ruido) y no cuando hay un único evento real; medir solo FP escondía el problema contrario. Sin explicar: no hubo hits de Reuters/Bloomberg del veto aunque la query 1 de NewsAPI debería traerlos. Salud de fuentes: NewsAPI y GNews OK; muertas `tpa_tanzania` y `cfm_mozambique` (~170 fallos seguidos) y `miningmx` (XML corrupto, 49 fallos). Plan acordado: (1) `armed conflict` con contexto + `kasumbalesa` como frases de evento; (2) "eventos críticos" que alertan solos, especificado primero en `scoring_rules.md` (habría alertado el 25 nov a las 08:02); (3) credibilidad de fuentes nuevas, Reuters ausente, fuentes muertas, una señal por artículo, fuentes independientes por evento; (4) Gemini y Fase 2.
- **2026-12-30**: Reconstrucción completa (v2) en vez de seguir parcheando. **Causa común de los fallos**: el sistema no recordaba nada entre ejecuciones y no había forma de medir si acertaba. Con titulares reales, la v1 detectaba 8 de 123 sobre el veto de la RDC: el diccionario pedía la frase "export ban" y la prensa escribe "halts", "suspends", "bans exports". Decisiones: SQLite; eventos persistentes; señales con dirección (levantar un veto no es una alarma); exposición por tipo de evento y zona; alerta por evento y no por suma de categorías.
  - **Lección 1, sobreajuste**: tres rondas de medida. Recall de cobalto en titulares ya usados: 98%; en nuevos: 56%, y tras ampliar vocabulario, 59% en otros nuevos. Las reglas tienen techo. Lo que salva al sistema es que un hecho importante genera muchos titulares: por evento, 10 de 12 a la primera.
  - **Lección 2, techos ocultos**: Cobre Panamá (~1,5% del cobre mundial) no podía alertar jamás por cómo estaban puestos los pesos. Igual que el veto en la v1. Desde ahora hay un test que comprueba que cada hecho mayor puede alertar con una sola agencia.
  - **Lección 3, mercado**: no hay indicio de ventaja. Los valores de EE. UU. no reaccionan al veto de forma distinguible del azar; el refinador chino Huayou sí salta, pero el primer día y no es operable en Alpaca. El sistema vale como alerta; como estrategia está por demostrar.
