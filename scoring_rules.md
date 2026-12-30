# scoring_rules.md — Modelo de eventos (v2)

> Especificación del modelo de detección, eventos y alertas.
> La v1 (puntuación por artículo) está en `docs/archivo_v1/scoring_rules.md`.
>
> **Qué va aquí y qué no.** Aquí van las reglas y su porqué. Los valores concretos de cada
> asset (impactos, zonas, exposiciones, reglas de detección) viven en
> `archivos_codigo/assets/<asset>/dictionary.py`, y `docs/generado/<asset>.md` los muestra en
> tablas generadas desde el código. En la v1 esas tablas se copiaban a mano y acabaron
> desincronizadas (`geo_boost` llevaba meses sin hacer nada).

---

## 1. Por qué se cambia el modelo

Medido el 2026-12-30 con titulares reales:

| Problema de la v1 | Dato |
|---|---|
| Recall muy bajo | De 123 titulares sobre el veto de la RDC, detectaba **8 (6,5%)**. En francés, 0 de 32 |
| Un evento único no podía alertar | Techo de 20,7 puntos con el umbral en 31 |
| Muchas noticias menores sí alertaban | 7 noticias de 8 puntos en categorías distintas sumaban 32 |
| Sin memoria entre ejecuciones | Cada run puntuaba solo lo nuevo y lo olvidaba |

La causa común es que **la unidad de análisis era el artículo, no el evento**.

## 2. Cadena de proceso

```
artículo ─▶ señales (reglas) ─▶ señal principal ─▶ evento persistente ─▶ política de alerta
```

1. **Detección**: las reglas buscan recall. Producen señales con categoría, zona y dirección.
2. **Una señal por artículo**: solo cuenta la más severa. Un artículo nunca suma dos veces.
3. **Evento**: agrupa las señales sobre lo mismo durante días, de varias fuentes.
4. **Alerta**: se decide por evento. **Los eventos nunca se suman entre sí.**

## 3. Severidad de una señal (0–100)

```
severidad = 100 × impacto × fuerza × exposición × relevancia × prominencia × modalidad
```

| Factor | Rango | Pregunta que responde |
|---|---|---|
| `impacto` | 0–1 | ¿Cuánto suministro puede quitar este tipo de evento en el peor caso razonable? |
| `fuerza` | 0–1 | ¿Es inequívoca la frase que ha disparado la regla? |
| `exposición` | 0–1 | ¿Cuánto importa **esta zona para este tipo de evento**? |
| `relevancia` | 0–1 | ¿Habla el artículo del mineral? |
| `prominencia` | 0–1 | ¿Es la noticia o una mención de pasada? |
| `modalidad` | 0–1 | ¿Es un hecho, una amenaza o una negación? |

Cada factor es interpretable por separado, así que una severidad rara se puede explicar.

### 3.1 Exposición: matriz tipo de evento × zona

Sustituye al peso único por zona. Un veto de exportación afecta a todo el país; un combate en
Kivu, a más de 1.000 km de las minas de cobalto, casi nada. En la v1 ambos valían 1,80.

- **La zona se busca cerca de la frase detectada** (o en el título), no en todo el artículo.
- **La zona concreta gana al país**: si aparecen "RDC" y "Kivu", el evento está en Kivu.
- Sin zona cercana se usa la más citada del texto, penalizada.
- Sin ninguna zona pero con el mineral en el título: `GLOBAL`.

**Países con una sola mina gigante.** Si en un país "la mina" es una sola y pesa más del 1% del
mundo (Grasberg en Indonesia, Cobre Panamá), su exposición no puede ser menor que la de una mina
cualquiera de Chile. Corregido el 2026-12-30: el techo de Cobre Panamá era 32, así que su cierre en
2023 no habría alertado nunca.

### 3.2 Relevancia: gradual, no binaria

La v1 descartaba o aceptaba. Ahora un conflicto armado en Katanga que no menciona cobalto baja
de severidad pero **sigue registrado** como evento en observación.

| Situación | Relevancia |
|---|---|
| Mineral en el título | 1,0 |
| Mineral cerca de la frase | 0,9 |
| Mineral en otra parte del texto | 0,6 |
| Término débil cerca ("critical minerals", una minera del sector) | 0,5 |
| Término débil en otra parte | 0,4 |
| Ninguna mención | 0,2 |

Las zonas físicamente críticas tienen un **mínimo** de relevancia: una huelga en Kolwezi importa
aunque el artículo no diga "cobalto". Las reglas genéricas (`strike`, `protests`, `flooding`)
exigen mención cercana o zona crítica.

Algunas reglas (precio, sanciones, demanda) exigen el **mineral mismo** cerca: "prices surge" con
un "mining" en el texto no dice nada del cobalto.

### 3.2 bis Prominencia

Titular 1,0 · primeras 60 palabras del cuerpo 0,85 · resto 0,5. Un análisis sobre Glencore que
recuerda el veto en el párrafo doce es un eco, no la noticia. Añadido tras el primer ciclo real
(2026-12-30), donde estos ecos puntuaban 100.

**El titular manda**: si el titular ya habla de un tipo de evento, el cuerpo no puede dar otra
versión de lo mismo ("Congo niega que vaya a vetar…" no puntúa como veto por el cuerpo).

### 3.3 Dirección

Cada señal tiene dirección: **+1** aprieta la oferta, **−1** la relaja. "Levantan el veto" no es
un veto con menos puntos: es un evento con efecto contrario en el precio.

- El verbo de alivio tiene que actuar **sobre** la restricción: "*lifts* export ban" es alivio;
  "export ban *lifts* prices" no.
- "*Resumes* exports" es alivio; "*resumes* export ban" es restricción.
- En una huelga, "suspender" es alivio (*suspend strike*), y echar a los huelguistas no lo es.
- "End" como fecha no es un final: "unsold by *end of year* citing export ban" sigue siendo
  restricción.
- **Nueva oferta** (`OPS-EXPANSION`): aprobar, ampliar o arrancar una mina, o producir más, es
  alivio, pero tarda años o ya está descontado. Tiene impacto 0,30 y grupo propio: se registra como
  contexto, no llega a alerta y no puede "cerrar" una parada de otra mina.

### 3.4 Modalidad

Hecho 1,0 · amenaza o condicional ("could", "threatens", "plans to") 0,6 · petición ("calls on…",
"urges") 0,4 · negado 0,2.

## 4. Eventos

Un evento se identifica por **asset + grupo de categoría + grupo de zona**. Un artículo se une al
evento abierto con la misma identidad si llega dentro de su ventana; si no, abre uno nuevo.

### 4.1 Confianza

```
confianza = 1 − Π (1 − 0,85 × credibilidad_i)     sobre fuentes independientes
```

- **Fuente independiente = medio distinto con texto distinto.** El mismo teletipo republicado en
  tres webs cuenta una vez, con la credibilidad más alta de las tres.
- Una fuente de primer nivel basta para 0,85. Dos fuentes desconocidas llegan a ~0,7.

### 4.2 Puntuación del evento

```
score = máx sobre s de [ s × confianza(evidencias con severidad ≥ s) ]
```

Es la mayor severidad que las fuentes sostienen. Un artículo exagerado de una web desconocida no
arrastra al evento, y añadir artículos menores no lo infla.

### 4.3 Vida del evento

- **Decaimiento**: el score vigente se reduce a la mitad cada N días sin noticias, con N según el
  tipo (un puerto cerrado envejece en días; un veto, en semanas).
- **Fases**: si llega evidencia contraria que supera 55 **y** el 90% del score vigente, el evento
  cambia de fase ("alivio" o "reactivación"). El segundo requisito evita que noticias mixtas lo
  hagan oscilar: en la simulación de sep-2025 (veto sustituido por cuotas) giraba 6 veces en 15 días. Solo cuenta la evidencia posterior al inicio de la fase.
- **Cierre**: cuando el score vigente cae por debajo de 5 y lleva más de 3 días sin noticias.

## 5. Niveles y alerta

| Score | Nivel | Qué hace el sistema |
|---|---|---|
| < 15 | VERDE | Se guarda |
| 15–40 | AMARILLO | En observación; sale en el resumen semanal |
| 40–65 | NARANJA | **Email** |
| ≥ 65 | ROJO | **Email** |

Se envía un email solo cuando un evento:

1. supera 40 por primera vez;
2. **sube de nivel** desde la última alerta;
3. **cambia de fase** habiendo superado 40.

No hay recordatorios: el mismo veto no genera tres correos al día. Si el envío falla, la alerta
queda pendiente y se reintenta en el siguiente run.

### 5.1 SSC y SMC

Se conservan como **índices informativos**, y ya no disparan nada:

- **SSC** (1–2 semanas) = mayor score vigente × peso a corto de su categoría.
- **SMC** (1–3 meses) = mayor score vigente × peso a medio plazo.

Son un máximo y no una suma a propósito: diez problemas menores no son una crisis.

## 6. Capa LLM

Mismo esquema de salida que las reglas (categoría, zona, dirección, severidad). Tres modos con
`LLM_MODE`:

| Modo | Efecto |
|---|---|
| `off` (por defecto) | No se llama |
| `shadow` | Se llama y se guarda el resultado, **sin afectar** a eventos ni alertas |
| `on` | Corrige o descarta la señal de las reglas |

Se pasa a `on` cuando `shadow` demuestre sobre artículos etiquetados que mejora a las reglas.
No por intuición ni por la fecha.

## 7. Cómo cambiar el modelo

1. Cambiar esta spec si cambia una regla; el diccionario si solo cambia un dato.
2. Ejecutar `python -m run evaluar` antes y después, y comparar precisión y recall.
3. Añadir un test por cada bug.
4. Regenerar tablas: `python -m run docs` (un test falla si están desactualizadas).

**No se ajustan umbrales para ver más alertas.** Si falta un evento, se busca en qué factor se
perdió.

## 8. Limitaciones conocidas

- **Las reglas tienen techo.** Con titulares nuevos detectan el 59% en cobalto y el 32% en cobre (en
  cobre, 10 de 14 interrupciones y 0 de 17 noticias de más oferta; medido el 2026-12-30 antes de
  corregir). Ampliar vocabulario sube el conjunto con el que se ajusta, no el siguiente. Funciona
  porque un hecho importante genera muchos titulares: por evento, 10 de 12 a la primera.
- Las reglas no entienden contexto: una fábrica de bombones llamada "Cobalt" en Lubumbashi puede
  puntuar. Eso es trabajo de la capa LLM.
- Dos conflictos distintos en la misma zona y en la misma ventana se fusionan en un evento.
- Los artículos de opinión sobre un evento real cuentan como evidencia de ese evento.
- Impactos y exposiciones son juicio experto, no estimaciones estadísticas. La Fase 5 (retornos
  tras cada evento) es la que puede corregirlos.

## 9. Registro de cambios

- **v2.0 — 2026-12-30**: modelo de eventos. Sustituye suma por artículos, `geo_boost`,
  `requires_context` binario y umbrales SSC/SMC.
- **v1.1 — 2026-05** y **v1.0 — 2025-05**: ver `docs/archivo_v1/scoring_rules.md`.
