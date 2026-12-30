# Estudio de eventos conocidos

> Generado con `python -m run estudio`. Retornos en exceso sobre el índice de referencia.

Pregunta: ¿se mueven estos valores cuando pasa algo de verdad? Se supone la noticia conocida a las 08:00 UTC de la fecha indicada.

- **Salto**: del cierre anterior al primero posterior. No se puede capturar, pero dice si el valor reacciona.
- **5 y 20 sesiones**: desde el primer cierre posterior, que es lo que podría operar el sistema.
- Las medias ya descuentan la tendencia del propio valor en estos dos años.
- **z**: media dividida entre su error típico (σ/√n). Por debajo de 2 no se distingue del azar.

## Cobalto

- 2025-02-24: La RDC suspende la exportación cuatro meses
- 2025-06-21: Prorroga la suspensión tres meses
- 2025-09-21: Sustituye el veto por cuotas
- 2026-11-23: Anuncia una nueva suspensión desde el 30 de noviembre

| Valor | Salto | z | 5 ses. | z | 20 ses. | z | n |
|---|---|---|---|---|---|---|---|
| ELBM | +4.4% | +0.6 | +1.7% | +0.1 | +20.7% | +1.0 | 4/4/4 |
| VALE | -0.6% | -0.7 | -0.1% | -0.0 | +3.8% | +0.9 | 4/4/4 |
| REMX | +0.1% | +0.1 | +2.4% | +0.9 | +14.6% | +2.4 | 4/4/4 |
| LIT | +0.2% | +0.2 | +1.9% | +1.1 | +5.1% | +1.4 | 4/4/4 |
| GLNCY | +0.4% | +0.4 | +2.5% | +1.2 | +3.7% | +0.8 | 4/4/4 |
| 603799.SS | +4.6% | +3.0 | +6.2% | +1.8 | +6.1% | +0.9 | 4/4/4 |

## Cobre

- 2025-08-01: Accidente mortal en El Teniente (Codelco)
- 2025-09-24: Freeport declara fuerza mayor en Grasberg
- 2026-08-06: La RDC prohíbe exportar concentrados
- 2026-09-24: BHP para Escondida tras un accidente mortal
- 2026-12-19: Chile suspende Los Bronces

| Valor | Salto | z | 5 ses. | z | 20 ses. | z | n |
|---|---|---|---|---|---|---|---|
| CPER | +1.3% | +1.6 | -1.9% | -1.1 | -1.7% | -0.5 | 5/5/4 |
| COPX | +0.4% | +0.4 | +0.7% | +0.3 | +0.3% | +0.1 | 5/5/4 |
| FCX | -3.5% | -3.0 | -1.1% | -0.4 | +1.7% | +0.3 | 5/5/4 |
| SCCO | +1.1% | +0.9 | +0.1% | +0.0 | -0.9% | -0.2 | 5/5/4 |

## Cómo leerlo

Son cuatro o cinco hechos por mineral, elegidos sabiendo que fueron importantes, y treinta casillas: por puro azar se espera alguna z cercana a 2. Los periodos de 20 sesiones además comparten la subida del sector de 2025. Sirve para descartar instrumentos, no para demostrar que alguno funcione. La prueba válida será la de las alertas que el sistema emita a partir de ahora (`python -m run informe`).
