# 🗺️ HOJA DE RUTA — Sistema multi-asset

> Roadmap estratégico del proyecto. Versión pública (versionada en Git).
> Última revisión: 2026-12-02

---

## 🎯 Visión del proyecto

Sistema **multi-asset de alerta temprana sobre materias primas** con capa de analista LLM y validación por paper trading. La primera implementación (cobalto) está operativa y sirve como arquitectura de referencia.

**Meta final**: framework generalizable donde añadir un asset nuevo (cobre, litio, petróleo…) requiera solo cambiar el diccionario y la lista de fuentes — no reescribir la pipeline de scoring. El sistema alimenta eventos estructurados a un analista LLM que produce razonamiento auditable (factores, escenarios, riesgos) en JSON, que luego dirige paper trading automatizado vía Alpaca para medir performance objetivamente.

**Sin asunción de alpha desde el día 1.** El sistema se valida empíricamente mediante paper trading antes de cualquier consideración de capital real.

---

## 🏗️ Arquitectura objetivo

```
[Fuentes RSS/API multi-asset]  →  [Framework scoring + Gemini context]
                                          ↓
                                  [JSON acumulativo de eventos]
                                          ↓
                                  [Analista LLM — razonamiento estructurado JSON]
                                          ↓
                                  [Trader automatizado — Alpaca paper]
                                          ↓
                                  [Dashboard de métricas]
```

**Principio núcleo**: el analista LLM NO toma decisiones ciegas. Emite **razonamiento estructurado** (factores alcistas, factores bajistas, escenarios, probabilidades, riesgos). La decisión final combina ese razonamiento con reglas explícitas, lo que hace al sistema **auditable, debuggable y aprendible**.

---

## 📊 Estado del proyecto (2026-12-02)

### ✅ Completado
- **Fase 1** — framework extraído (`archivos_codigo/framework/` + `assets/cobalt/` + `tests/`), cron VM en el nuevo entry point
- **Fase 1.5 (en curso)** — pipeline de fuentes saneado: 26 RSS + 3 scraping + ACLED + NewsAPI + GNews, dedup cross-API por URL normalizada, observabilidad por hit
- **Precisión del scoring (may–oct 2026)** — cuatro causas de falsos positivos eliminadas: substring en keywords, substring en geo/ancla, colisiones de términos geo (`beni`, `cfm`) y boilerplate de páginas en `full_text`
- **Medición del ruido tras el fix de boilerplate** (audit 2026-12-02): FP 90% → **60%**
- 65 tests sintéticos de regresión (cada fix con el suyo)
- Gemini implementado pero **desactivado** en producción

### ⚠️ Hallazgo del 2026-12-02
El veto a la exportación de cobalto de la RDC (precio +33%) se detectó 5 veces y **nunca alertó**. Un evento único no puede cruzar el umbral por diseño de la agregación (mejor hit por cluster; techo SSC 20.7 / SMC 24.8). Ver nota del 2026-12-02 al final.

### ❌ Pendiente (por orden acordado)
1. **Quitar ruido respaldado por datos**: `armed conflict` → `requires_context=True`; `kasumbalesa` → solo frases de evento ← siguiente paso
2. **Falso negativo**: "eventos críticos" que alertan solos (opción A, proponer en `scoring_rules.md` y validar antes de codificar); memoria entre runs (opción B) solo tras FP < 30%
3. Credibilidad de fuentes nuevas, investigar por qué NewsAPI no trajo Reuters del veto, limpiar fuentes muertas (`tpa_tanzania`, `cfm_mozambique`, `miningmx`)
4. Contar una vez por artículo en la agregación + redefinir "fuentes independientes" (por evento, no por categoría)
5. Rebajar el lenguaje "Por qué actuar ahora" del email mientras la tasa de FP sea alta
6. Activar Gemini con FP < 30% sostenido y el falso negativo resuelto
7. Fase 2 (cobre) → Fase 3 (analista LLM) → Fase 4 (Alpaca) → Fase 5 (métricas)

---

## 🛣️ Roadmap por fases

**Regla de oro**: NO saltarse fases. End-to-end feo > parte perfecta.

---

### FASE 1 — Extraer framework como librería  *(estimado: 1-2 semanas)*

**Objetivo**: añadir un nuevo asset = cambiar UN diccionario, no copiar 1000 líneas.

**Por qué primero**: construir el segundo asset sin esta extracción genera dos copias divergentes del scorer en un mes.

**Estructura objetivo** (todo bajo `archivos_codigo/`):
```
archivos_codigo/
├── framework/
│   ├── sources.py       # clase base RSSFetcher, ScrapingFetcher, APIFetcher
│   ├── scoring.py       # score_article(article, cfg) genérico + AssetConfig
│   ├── aggregator.py    # aggregate_scores con clustering temporal
│   ├── llm_validator.py # capa Gemini (Path A / Path B / dispatcher)
│   └── state.py         # load_state, save_state, dedup, source_health
├── assets/
│   ├── cobalt/
│   │   ├── dictionary.py    # KEYWORDS, GEO_TERMS, multipliers + COBALT_CONFIG
│   │   └── main.py          # orquestador (cron point)
│   └── copper/              # se añade en FASE 2
├── tests/
│   └── synthetic_articles.py  # los 9 + casos de clustering
├── legacy/
│   └── main_scorer.py        # monolito pre-extracción (referencia)
└── MAPA_SCORER.html / .md    # mapa visual del monolito legacy
```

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

**Estado: 🔵 EN CURSO** (pipeline completo desde 2026-05-18; may–oct dedicado a precisión del scoring tras ver ~90% de falsos positivos en producción). Audit 2026-12-02: FP bajó a 60% y apareció un falso negativo estructural (un evento único crítico no puede alertar). Ver Notas/insights al final.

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
- [ ] **`armed conflict` → `requires_context=True`** (4 FP de 15 en el audit del 2026-12-02). Se asume perder casos tipo "Kabila lidera alianza armada" si no mencionan cobalto. Test sintético
- [ ] **`kasumbalesa` deja de ser keyword suelto**: es un topónimo (3 FP por un interconector eléctrico Zambia-RDC). Sustituir por frases de evento ("kasumbalesa border closed", "queue at kasumbalesa"…). Test sintético
- [ ] **Falso negativo de eventos únicos críticos** — opción A: REG-EXPORT-BAN con ancla cobalto en GEO-01/GEO-07 alerta por sí solo. Proponer en `scoring_rules.md`, validar con el propietario, luego código + test. Opción B (memoria 48–72h entre runs) solo tras FP < 30%
- [ ] **Credibilidad de fuentes nuevas** que llegan vía APIs (naturalnews, biztoc, slashdot…): hoy caen al default 0.70 y no cuentan para el bonus multi-fuente
- [ ] **Investigar por qué NewsAPI no trajo Reuters/Bloomberg del veto de la RDC**
- [ ] **Limpiar fuentes muertas**: `tpa_tanzania`, `cfm_mozambique` (~170 fallos seguidos), `miningmx` (XML corrupto)
- [ ] **Decidir `requires_context=True`** para el resto de keywords genéricos (`coup d'etat`, `military takeover`, `mine collapse`, `flash flood`, `cyclone`, `strike`, `port strike`, `sanctions`, `trade embargo`) cuando haya datos que lo justifiquen. En el audit del 2026-12-02 `coup d'etat`/`military takeover` solo dieron 2 FP sin geo (3.2–3.4, inofensivos)
- [ ] **Contar una vez por artículo** en `aggregate_scores` (hoy un artículo con 2 keywords suma como 2 señales) y **redefinir "fuentes independientes"** como fuentes sobre el mismo evento (hoy 6 artículos no relacionados con la misma categoría cuentan como confirmación cruzada)
- [ ] **Rebajar el lenguaje del email** ("Por qué actuar ahora", ventana de entrada 48-72h) mientras la tasa de FP sea alta — sugiere una precisión que el sistema no tiene
- [ ] **Decisión sobre activar Gemini** cuando la señal sea limpia y el falso negativo esté resuelto (antes filtraría ruido que debe arreglarse en el scoring, y no puede crear alertas que la agregación no emite)
- [ ] **Dedup cross-run con title similarity** (anotado para más adelante). La URL normalization cubre variaciones triviales pero NO "mismo contenido republicado en otro dominio" (Reuters→Yahoo Finance). Requiere extender schema de `processed_urls` para guardar titles. Esperar 1-2 semanas de datos para decidir si justifica el esfuerzo.
- [ ] Decidir si cambiar de proveedor de VM (Hetzner/OVH) para sortear bloqueo IP de mining.com. Esperar datos.

**Criterio de éxito**: 
- ≥3 fuentes cobalto-específicas activas entregando ≥10 artículos cobalto-relevantes/semana en agregado
- Hits/día reales ≥1 en promedio durante 7 días consecutivos
- **Tasa de falsos positivos < 30%** en esos 7 días (añadido 2026-10-15: sin este criterio, "≥1 hit/día" se cumplía con puro ruido)
- **Un evento único crítico confirmado alerta por sí solo** (añadido 2026-12-02: el veto de la RDC se detectó 5 veces y nunca alertó)
- ≥80% del config en estado OK (no DEGRADED) durante 7 días consecutivos

**Anti-patrón a evitar**: investigar fuentes durante semanas sin avanzar al siguiente paso. Si tras 8h de research no se han encontrado ≥3 fuentes nuevas viables, **bajar el estándar** (aceptar fuentes con cobertura cobalto incidental pero alto volumen, como Reuters business general) y avanzar — siempre se pueden refinar después con paper trading real (Fase 6).

---

### FASE 2 — Segundo asset: COBRE  *(estimado: 1 semana)*

**Por qué cobre específicamente**:
- Mercado más líquido que cobalto → menor riesgo de proxy disfuncional en paper trading
- Hay futuros (CME) y ETFs (COPX) → instrumentos operables disponibles
- Misma geografía base que cobalto (Chile, Perú, DRC, Zambia) → mucha estructura geo reutilizable
- Correlación cobre/cobalto → tu sistema cobalto ya te informa parcialmente del cobre

**Tareas concretas**:
- [ ] Crear `assets/copper/dictionary.py` con ~100 keywords iniciales
- [ ] Identificar 8-10 fuentes RSS específicas de cobre (Reuters Metals, Mining.com Copper, Codelco news, etc.)
- [ ] Crear `assets/copper/main.py` (clon del cobalto, distinto dictionary)
- [ ] Configurar cron en VM para correr también el de cobre
- [ ] Verificar que produce alertas razonables (no obsesionarse con perfección)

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
- [ ] Diseñar el `response_schema` formal en Pydantic o equivalente
- [ ] Implementar `framework/analyst.py` que reciba hits + memoria y devuelva este JSON
- [ ] Implementar `framework/event_memory.py` (qué guardar, qué truncar tras 30 días)
- [ ] Conectar al main loop: cada alerta → llamada al analista → guardar output
- [ ] Logging detallado: cada decisión registrada con su input completo

**Anti-patrón**: NUNCA usar Gemini en modo conversacional libre. SIEMPRE `response_schema`. SIEMPRE estructura forzada.

**Criterio de éxito**: mismo input dos veces → outputs con estructura idéntica y razonamiento coherente (los LLMs tienen variabilidad — buscamos coherencia, no identidad).

---

### FASE 4 — Paper trading mínimo viable  *(estimado: 1 semana)*

**Plataforma**: **Alpaca** (https://alpaca.markets/)
- Free tier: paper trading ilimitado
- API moderna, Python SDK bien documentado
- US stocks + crypto (cubre LIT, REMX, COPX, mining stocks)

**Tareas concretas**:
- [ ] Crear cuenta Alpaca, conseguir API keys de paper trading
- [ ] Implementar `framework/trader.py` que:
  - Lea el output JSON del analista
  - Aplique **reglas claras de sizing** (max 5% capital por trade, escritas en código)
  - Ejecute órdenes en Alpaca paper
  - Registre cada operación con: timestamp, ticker, dirección, sizing, razón, JSON del analista que la motivó
- [ ] Definir **reglas de salida** (no negociables):
  - Stop loss: -5% por trade
  - Take profit: +10% por trade
  - Tiempo máximo: 30 días por posición
- [ ] Logging exhaustivo: cada operación trazable hasta el evento que la causó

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
- [ ] Dashboard simple (puede ser Jupyter notebook semanal)
- [ ] Tabla de operaciones: fecha, asset, dirección, sizing, P&L, razón
- [ ] Tabla de eventos: timestamp, asset, hits, decisión analista, ejecutado, resultado
- [ ] Gráficos: equity curve, drawdown, distribución de P&L por trade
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
| Latencia signal → orden | < 1h | > 4h | timestamp noticia vs orden Alpaca |
| Hits/día por asset | 5-20 | 0 o >100 | logs |
| Llamadas Gemini/día | < 1500 (free) | rate limit | logs Gemini |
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
- ✅ ACLED: developer.acleddata.com
- ✅ NewsAPI.org: newsapi.org (100 req/día, delay 24h)
- ✅ GNews.io: gnews.io (100 req/día, real-time)
- ⏳ Alpaca: alpaca.markets/signup (Fase 4)
- ✅ GitHub
- ✅ GCP

---

## 📅 Tracking de progreso

> Marcar [x] al completar. NO saltarse fases.

### Fase 1 — Framework librería
- [x] Estructura `archivos_codigo/framework/` y `archivos_codigo/assets/cobalt/` creadas
- [x] `archivos_codigo/framework/sources.py` extraído
- [x] `archivos_codigo/framework/scoring.py` extraído (incluye `AssetConfig` dataclass)
- [x] `archivos_codigo/framework/aggregator.py` extraído
- [x] `archivos_codigo/framework/llm_validator.py` extraído
- [x] `archivos_codigo/framework/state.py` extraído
- [x] `archivos_codigo/assets/cobalt/dictionary.py` con todos los keywords y geo
- [x] `archivos_codigo/assets/cobalt/main.py` simplificado a orquestación
- [x] Tests sintéticos cobalto siguen pasando 9/9 (+ 4 casos de clustering)
- [x] Cron en VM apunta al nuevo entry point

### Fase 1.5 — Saneamiento de fuentes
- [x] Limpieza de fuentes confirmadamente rotas (6 eliminadas, 3 renombradas)
- [x] Fix del bug DEGRADED-forever en `framework/state.py`
- [x] Tests sintéticos del fix DEGRADED (4 casos SH-1 a SH-4)
- [x] +9 fuentes nuevas curl-tested (cobalt_institute, australian_mining, cnbc_commodities, resource_world, ns_energy, oilprice_main, investing_commodities, +2 descartadas tras forensic audit)
- [x] **Integración NewsAPI.org** como fetcher genérico del framework (3 queries cobalto, full_text=True)
- [x] **Integración GNews.io** como segundo API (real-time, complementario, sleep 2s entre queries por rate limit)
- [x] **Observabilidad por hit**: log INFO con keyword/categoría/score/geo por cada artículo que dispara (`HIT [...]` en `scorer.log`)
- [x] **URL normalization** para dedup estable cross-API (`_normalize_url` strip query/fragment/www/slash + backwards-compat con state.json viejo)
- [x] **Gap militar deployment** cubierto en GEO-CONFLICT: +20 keywords EN/FR/ES/PT + artículo sintético #10 bloquea regresión
- [x] Fix logging: COBALT_TEST_MODE=1 ya NO contamina scorer.log de producción (solo consola en modo test)
- [x] Observación del cron may–oct: ~90% falsos positivos, causas diagnosticadas
- [x] Word boundaries en keywords (`854ceb2`) y en geo/ancla (`8a4131e`)
- [x] Quitar `beni`/`cfm` de términos geo (`c663283`)
- [x] Extraer solo `<p>` en `full_text` para eliminar boilerplate (`29500d9`)
- [x] Medir ruido tras el fix de boilerplate (audit 2026-12-02: 60% FP)
- [ ] `armed conflict` → `requires_context=True` + test
- [ ] `kasumbalesa` → frases de evento en vez de topónimo suelto + test
- [ ] Falso negativo: eventos críticos que alertan solos (spec en `scoring_rules.md` validada → código → test)
- [ ] Credibilidad de fuentes nuevas vía APIs + investigar ausencia de Reuters del veto RDC
- [ ] Limpiar fuentes muertas (`tpa_tanzania`, `cfm_mozambique`, `miningmx`)
- [ ] Decidir `requires_context=True` en el resto de keywords genéricos (con artículos reales)
- [ ] Una señal por artículo en la agregación + "fuentes independientes" por evento
- [ ] Rebajar lenguaje "Por qué actuar ahora" en el email
- [ ] **Dedup robusto cross-run con title similarity** — la URL normalization no cubre "mismo contenido republicado en otro dominio"
- [ ] Hits/día reales ≥1 en promedio durante 7 días consecutivos **con tasa de FP < 30%**
- [ ] Decisión sobre activar Gemini en producción (cuando la señal sea limpia)

### Fase 2 — Cobre
- [ ] `assets/copper/dictionary.py` con ~100 keywords
- [ ] Fuentes RSS de cobre identificadas (≥ 8)
- [ ] Sistema corre para cobre sin errores
- [ ] ≥ 3 alertas de ejemplo generadas en primera semana

### Fase 3 — Analista LLM
- [ ] Schema JSON definido y documentado
- [ ] Prompt template con `response_schema`
- [ ] `framework/analyst.py` implementado
- [ ] `framework/event_memory.py` implementado
- [ ] Integrado en main loop
- [ ] Cada decisión logueada con input completo

### Fase 4 — Paper trading
- [ ] Cuenta Alpaca creada
- [ ] `framework/trader.py` implementado
- [ ] Reglas de sizing en código (max 5% por trade)
- [ ] Reglas de salida en código (SL -5%, TP +10%, tiempo máx 30d)
- [ ] Primera operación paper end-to-end
- [ ] Loop completo corriendo en cron

### Fase 5 — Métricas
- [ ] Dashboard de operaciones funcional
- [ ] Latencia signal → orden medida automáticamente
- [ ] Test de consistencia analista automático (10×/sem)
- [ ] ≥ 30 operaciones acumuladas para análisis

### Fase 6 — Optimización
- [ ] Primera iteración de mejora basada en datos reales
- [ ] (continua, no se cierra)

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
