# data_sources.md — De dónde salen las noticias

> Lista viva en `archivos_codigo/assets/feeds.py` y `docs/generado/`. Aquí está el porqué.
> Versión anterior: `docs/archivo_v1/data_sources.md`.

## Vías de entrada

| Vía | Qué trae | Clave | Retraso |
|---|---|---|---|
| **RSS** (30 medios, comunes a todos los minerales) | Minería, prensa africana, puertos, Asia, materias primas | No | Horas |
| **Búsquedas RSS de Google News** (5 por mineral) | Titular y medio: Reuters, FT, Bloomberg… | No | Minutos-horas |
| **GNews** | Artículos por consulta | `GNEWS_KEY` | Bajo |
| **NewsAPI** | Artículos por consulta | `NEWSAPI_KEY` | 24 h en el plan gratuito |
| **Yahoo Finance** | Cierres diarios para analista y papel | No | Fin de sesión |

Se descarga la página completa (solo los `<p>`) de los artículos que mencionan el mineral, una zona
o el sector. Máximo 120 por ejecución.

## Reglas de ingesta

- Ventana de 48 h. Nada entra dos veces: URL canónica, y mismo medio con mismo titular.
- Peticiones a un mismo dominio, en serie y con pausa. Google responde 429 si van en paralelo.
- Una fuente caída no detiene el ciclo. Los fallos se ven en `python -m run estado`.
- **Un portal que no responde nunca es una señal.** Los puertos africanos se caen a menudo.

## Credibilidad

Cada medio tiene un valor 0–1 en `assets/common.py` (agencias 1,0; especializados 0,75–0,95; regionales
0,65–0,85; desconocidos 0,55). Se usa el **medio original**, no el agregador que lo trajo. La
independencia entre fuentes se explica en `scoring_rules.md` §4.1.

## Retiradas

| Fuente | Motivo |
|---|---|
| ACLED | Las claves antiguas dejaron de valer en sep-2025; ahora exige OAuth con usuario. Sus datos llegan con días de retraso y los conflictos ya entran por prensa. Si se quiere recuperar: `POST https://acleddata.com/oauth/token` |
| Portales de puertos (Transnet, TPA, CFM) | Dos llevaban ~170 fallos seguidos. Los cierres de puertos llegan por prensa sectorial |
| `miningmx`, `cobalt_institute` | Feed corrupto y feed vacío |
| `mining.com` directo | Bloquea IPs de GCP. Sus titulares entran por la búsqueda de Google |

## Sin comprobar

- **Las búsquedas de Google News y Yahoo desde la IP de GCP.** Desde un PC doméstico funcionan. En
  mayo se retiraron por "devolver vacío", pero eran consultas sin `when:`. Mirar `run estado` tras el
  primer ciclo.
- `australian_mining` y `resource_world` dan 403 desde el PC; en la VM funcionaban.
- **NewsAPI**: sus términos limitan el plan gratuito a desarrollo. Usarlo en un cron es decisión del
  propietario; sin `NEWSAPI_KEY` el sistema simplemente no lo consulta.
