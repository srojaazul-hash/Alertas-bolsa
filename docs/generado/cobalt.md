# COBALTO — valores del modelo

> Generado con `python -m run docs`. No editar a mano: cambiar
> `archivos_codigo/assets/cobalt/dictionary.py` o `assets/common.py`.

## Tipos de evento

| Categoría | Qué es | Impacto | Alcance | Evento | Vida media (d) | SSC | SMC |
|---|---|---|---|---|---|---|---|
| `REG-EXPORT-BAN` | Veto o suspensión de exportaciones | 1.00 | NACIONAL | EXPORTACION | 21 | 1 | 1 |
| `REG-EXPORT-LIMIT` | Cuotas o límites a la exportación | 0.75 | NACIONAL | EXPORTACION | 21 | 1 | 1 |
| `REG-NATIONAL` | Nacionalización | 0.85 | NACIONAL | NACIONALIZACION | 21 | 0.6 | 1 |
| `REG-LICENSE` | Suspensión o revocación de licencias | 0.65 | NACIONAL | LICENCIAS | 14 | 1 | 1 |
| `REG-TAX` | Impuestos o royalties mineros | 0.45 | NACIONAL | FISCAL | 21 | 0.5 | 1 |
| `GEO-COUP` | Golpe de estado | 0.85 | NACIONAL | GOLPE | 14 | 1 | 1 |
| `GEO-SANCTION` | Sanciones o embargo | 0.60 | NACIONAL | SANCIONES | 21 | 0.6 | 1 |
| `GEO-CONFLICT` | Conflicto armado | 0.75 | SITIO | CONFLICTO | 10 | 1 | 1 |
| `GEO-PROTEST` | Protestas | 0.30 | SITIO | PROTESTAS | 5 | 1 | 0.5 |
| `OPS-HALT` | Parada de mina o planta | 0.80 | SITIO | PARADA | 10 | 1 | 0.7 |
| `OPS-FORCE-MAJEURE` | Fuerza mayor | 0.80 | SITIO | PARADA | 14 | 1 | 0.7 |
| `OPS-CUT` | Recorte de producción | 0.45 | SITIO | PARADA | 14 | 0.7 | 1 |
| `OPS-EXPANSION` | Nueva oferta (aprobación, ampliación o arranque) | 0.30 | SITIO | OFERTA | 30 | 0 | 1 |
| `OPS-ACCIDENT` | Accidente minero | 0.45 | SITIO | PARADA | 7 | 1 | 0.4 |
| `LAB-STRIKE` | Huelga | 0.70 | SITIO | HUELGA | 7 | 1 | 0.6 |
| `LAB-STRIKE-THR` | Amenaza de huelga | 0.35 | SITIO | HUELGA | 7 | 0.6 | 1 |
| `LOG-PORT` | Puerto cerrado o congestionado | 0.70 | TRANSITO | PUERTO | 7 | 1 | 0.5 |
| `LOG-RAIL` | Interrupción ferroviaria | 0.60 | TRANSITO | TRANSPORTE | 5 | 1 | 0.5 |
| `LOG-ROAD` | Carretera o frontera cortada | 0.60 | TRANSITO | TRANSPORTE | 5 | 1 | 0.5 |
| `FMA-FLOOD` | Inundación o ciclón | 0.45 | SITIO | CLIMA | 5 | 1 | 0.4 |
| `FMA-POWER` | Corte de suministro eléctrico | 0.45 | SITIO | ENERGIA | 7 | 1 | 1 |
| `DEM-SURGE` | Aumento de demanda o escasez | 0.35 | MERCADO | DEMANDA | 21 | 0.5 | 1 |
| `DEM-SUBSTITUTE` | Sustitución tecnológica | 0.30 | MERCADO | SUSTITUCION | 30 | 0 | 1 |
| `MKT-PRICE` | Movimiento brusco de precio | 0.38 | MERCADO | PRECIO | 5 | 1 | 0.5 |

## Exposición por zona

Cuánto importa la zona según el alcance del evento. Las que no salen usan 0.03.

| Zona | Nacional | Sitio | Transito |
|---|---|---|---|
| RD Congo (`RDC`) | 1.00 | 0.50 | 0.60 |
| Cinturón del cobre (Katanga/Lualaba) (`RDC-CINTURON`) | 1.00 | 1.00 | 0.90 |
| Global, sin zona (`GLOBAL`) | 0.80 | 0.40 | 0.30 |
| Zambia (`ZAMBIA`) | 0.35 | 0.30 | 0.80 |
| Sudáfrica (corredor sur) (`SUDAFRICA`) | 0.25 | — | 0.70 |
| Tanzania (corredor central) (`TANZANIA`) | 0.25 | — | 0.70 |
| Este de la RDC (Kivu/Ituri) (`RDC-ESTE`) | 0.60 | 0.12 | 0.10 |
| Angola (corredor de Lobito) (`ANGOLA`) | 0.25 | — | 0.50 |
| China (`CHINA`) | 0.50 | 0.35 | 0.30 |
| Indonesia (`INDONESIA`) | 0.50 | 0.45 | 0.30 |
| Mozambique (corredor de Beira) (`MOZAMBIQUE`) | 0.15 | — | 0.50 |
| Cuba (`CUBA`) | 0.20 | 0.20 | — |
| Europa (`EUROPA`) | 0.15 | 0.20 | — |
| Australia (`AUSTRALIA`) | 0.15 | 0.15 | — |
| Canadá (`CANADA`) | 0.15 | 0.15 | — |
| Filipinas (`FILIPINAS`) | 0.15 | 0.15 | — |

## Relevancia mínima sin nombrar el mineral

| Alcance | Zona | Mínimo |
|---|---|---|
| SITIO | `RDC-CINTURON` | 0.60 |
| TRANSITO | `RDC-CINTURON` | 0.60 |
| TRANSITO | `ZAMBIA` | 0.50 |
| TRANSITO | `SUDAFRICA` | 0.40 |
| TRANSITO | `TANZANIA` | 0.40 |
| NACIONAL | `RDC` | 0.60 |
| NACIONAL | `RDC-CINTURON` | 0.60 |

## Reglas de detección

`A ~ B (n)` = un término de A a n palabras o menos de uno de B, en cualquier orden.

| Categoría | Fuerza | Dirección | Exige | Patrón |
|---|---|---|---|---|
| `REG-EXPORT-BAN` | 1.0 | aprieta | mineral, sector o zona crítica | ban, bans, banned, banning, bar, bars, barred, halt… (+46) **~** export, exports, exporting, exportation, exportations, shipment, shipments, exporters… (+7) (6) |
| `REG-EXPORT-LIMIT` | 1.0 | aprieta | mineral, sector o zona crítica | quota*, curb*, restrict*, limit, limits, limited, control*, cap… (+7) **~** export, exports, exporting, exportation, exportations, shipment, shipments, exporters… (+7) (5) |
| `REG-EXPORT-LIMIT` | 0.8 | aprieta | mineral, sector o zona crítica | export condition*, export rule*, export permit*, export licen*, conditions d'exportation |
| `REG-EXPORT-BAN` | 0.9 | alivia | mineral, sector o zona crítica | resum*, restart*, reopen*, allow*, authori*, reanud*, reprend*, reprise… (+3) **~** exports, shipments, exporting, exportations, exportaciones, exportacoes (3) |
| `REG-LICENSE` | 1.0 | aprieta | — | suspend*, revok*, cancel*, withdraw*, strip*, suspendue*, revoc* **~** mining licen*, mine permit*, mining permit*, mining right*, licence miniere, permis minier*, licencia minera, concesion minera… (+1) (5) |
| `REG-LICENSE` | 0.9 | aprieta | mineral, sector o zona crítica | pull, pulls, pulled, revok*, suspend*, cancel*, reject*, annul*… (+1) **~** permit, permits, licence, licences, license, licenses, concession*, permis… (+2) (3) |
| `REG-LICENSE` | 0.8 | aprieta | — | artisanal mining ban, asm suspension, suspension exploitation artisanale, interdiction exploitation artisanale, mineria artesanal prohibida |
| `REG-TAX` | 0.9 | aprieta | mineral, sector o zona crítica | windfall tax, super profits tax, super-profits, redevance miniere, impuesto minero, royalty minerario, mining royalty increase |
| `REG-TAX` | 0.8 | aprieta | mineral, sector o zona crítica | rais*, hik*, increas*, new, higher **~** mining royalt*, mining tax*, royalt* (4) |
| `REG-NATIONAL` | 1.0 | aprieta | mineral, sector o zona crítica | nationaliz*, nationalis*, nacionaliz*, expropriat*, expropia*, state takeover of mine* |
| `GEO-COUP` | 1.0 | aprieta | — | military takeover, government overthrown, coup d'etat, military coup, coup attempt, prise de pouvoir militaire, golpe de estado, golpe militar… (+1) |
| `GEO-SANCTION` | 0.9 | aprieta | mineral | sanctions, trade embargo, asset freeze, sanctions commerciales, embargo comercial, sancoes comerciais |
| `GEO-CONFLICT` | 1.0 | aprieta | — | militia*, rebel, rebels, gunmen, militant*, insurgen*, armed group*, armed men… (+14) **~** return, returns, attack*, seiz*, captur*, occup*, kill*, clash*… (+9) (6) |
| `GEO-CONFLICT` | 1.0 | aprieta | — | attack*, seiz*, occup*, attaque*, ataque* **~** mine, mines, mining, mina, minas (4) |
| `GEO-CONFLICT` | 0.9 | aprieta | — | armed conflict, conflit arme, conflicto armado, conflito armado, security incident mine |
| `GEO-CONFLICT` | 0.8 | aprieta | mineral, sector o zona crítica | military, soldier*, army, troops, paramilitary, security forces, militaire*, armee… (+2) **~** deploy*, guard, militari*, deploie*, proteger, despliegue, destac* (4) |
| `GEO-CONFLICT` | 0.8 | aprieta | — | militarization of mines, militarisation of mines, militarisation mines, militarizacion minas, militarizacao minas, military to guard mines |
| `GEO-PROTEST` | 0.9 | aprieta | mineral, sector o zona crítica | protests, civil unrest, manifestations, troubles civils, protestos, protestas, riots |
| `OPS-HALT` | 1.0 | aprieta | mineral, sector o zona crítica | halt, halts, halted, halting, suspend*, suspension, shut, shuts… (+27) **~** mine, mines, mining, smelter, smelters, smelting, refinery, refineries… (+43) (7) |
| `OPS-HALT` | 0.9 | aprieta | mineral, sector o zona crítica | suspend, suspends, suspended, shuts, suspendido, suspende **~** miner, mining company, producer, subsidiary, minera, filiale (4) |
| `OPS-HALT` | 0.8 | aprieta | — | seal, seals, sealed, scelle* **~** offices, mine, mines, site, sites (3) |
| `OPS-FORCE-MAJEURE` | 1.0 | aprieta | mineral, sector o zona crítica | force majeure, fuerza mayor |
| `OPS-CUT` | 1.0 | aprieta | mineral, sector o zona crítica | cut, cuts, cutting, lower*, reduc*, slash*, trim*, recort*… (+2) **~** output, production, guidance, produccion, operations, mining, quota* (4) |
| `OPS-CUT` | 0.9 | aprieta | mineral, sector o zona crítica | output, production, mine supply **~** fall, falls, fell, drop, drops, dropped, declin*, slump*… (+3) (1) |
| `OPS-CUT` | 0.9 | aprieta | mineral, sector o zona crítica | miss, misses, missed **~** output, production, guidance (3) |
| `OPS-CUT` | 0.9 | aprieta | mineral, sector o zona crítica | produccion, oferta minera, production miniere, producao **~** cae, caen, cayo, caida, retroced*, desplom*, baisse, recule… (+2) (5) |
| `REG-LICENSE` | 0.6 | aprieta | mineral, sector o zona crítica | moratorium, moratoire, moratoria **~** mine, mines, mining, smelter, smelters, smelting, refinery, refineries… (+43) (3) |
| `OPS-EXPANSION` | 1.0 | alivia | mineral, sector o zona crítica | approv*, greenlight*, green light, clears way, expand*, expansion, begin*, start*… (+8) **~** mine, mines, mining, smelter, refinery, copper project, cobalt project, mina… (+4) (4) |
| `OPS-EXPANSION` | 0.9 | alivia | mineral, sector o zona crítica | output, production **~** rise, rises, rose, climb*, grow, grows, grew, record (1) |
| `OPS-EXPANSION` | 0.9 | alivia | mineral, sector o zona crítica | produccion, production miniere **~** crece, crecio, sube, aumenta, aumento, augmente (6) |
| `DEM-SURGE` | 0.9 | aprieta | mineral | supply shock, supply crunch, supply squeeze, supply deficit, tightening supply, tight supply, supply shortage* |
| `OPS-HALT` | 0.9 | alivia | mineral, sector o zona crítica | resum*, restart*, reopen*, allow*, authori*, reanud*, reprend*, reprise… (+5) **~** mine, mines, operations, production, output, plant, smelter, refinery… (+3) (4) |
| `OPS-ACCIDENT` | 1.0 | aprieta | — | collaps*, landslide*, explosion*, cave-in, cave in, accident*, mudslide*, mudflow… (+14) **~** mine, mines, miner, miners, mining, site minier, sites miniers, miniere*… (+15) (6) |
| `OPS-ACCIDENT` | 0.8 | aprieta | mineral, sector o zona crítica | dead, death, deaths, dies, die, killed, kills, fatal… (+10) **~** mine, mines, miner, miners, mining, site minier, sites miniers, miniere*… (+15) (7) |
| `OPS-ACCIDENT` | 1.0 | aprieta | — | dam, dams, dyke, tailings, digue, presa, relaves **~** fail*, collaps*, burst*, breach*, spill*, rupture*, leak*, colaps*… (+1) (3) |
| `LAB-STRIKE` | 1.0 | aprieta | — | strike, strikes, striking, walkout, walk out, work stoppage, stoppage, greve… (+5) **~** worker*, miner, miners, union, unions, labor, labour, employee*… (+13) (5) |
| `LAB-STRIKE` | 1.0 | aprieta | mineral, sector o zona crítica | strike, walkout, stoppage, huelga, greve, labor dispute, labour dispute **~** mine, mines, mining, smelter, smelters, smelting, refinery, refineries… (+43) (5) |
| `LAB-STRIKE` | 1.0 | aprieta | mineral, sector o zona crítica | huelga, huelgas, greve, greves, paro **~** mina, minas, minera, minero*, cobre, codelco, sindicato*, trabajadores… (+8) (8) |
| `LAB-STRIKE-THR` | 1.0 | aprieta | mineral, sector o zona crítica | strike, industrial action, walkout **~** reject*, vote*, ballot*, paving way, looms, looming, avert*, avoid*… (+2) (5) |
| `LAB-STRIKE` | 1.0 | aprieta | — | mining strike, mine strike, on strike, strike action, general strike, greve miniere, huelga minera, greve mineira… (+2) |
| `LAB-STRIKE-THR` | 1.0 | aprieta | mineral, sector o zona crítica | labor dispute, labour dispute, strike threat, strike notice, strike ballot, workers threaten, menace de greve, preavis de greve… (+2) |
| `LAB-STRIKE` | 0.9 | alivia | mineral, sector o zona crítica | strike ended, strike called off, workers return to work, ends strike, strike ends, greve terminee, huelga terminada, greve encerrada… (+1) |
| `LOG-PORT` | 1.0 | aprieta | — | durban, beira, dar es salaam, lobito, nacala, richards bay, walvis bay, port… (+9) **~** strike*, clos*, shut*, halt*, blockad*, paralys*, greve, huelga… (+4) (4) |
| `LOG-PORT` | 0.7 | aprieta | — | durban, beira, dar es salaam, lobito, nacala, richards bay, walvis bay, port… (+9) **~** congest*, backlog*, gridlock, queue*, delays, crisis, bottleneck* (3) |
| `LOG-PORT` | 0.7 | alivia | — | durban, beira, dar es salaam, lobito, nacala, richards bay, walvis bay, port… (+9) **~** reopen*, back to normal, fully operational, restor*, resum* (5) |
| `LOG-RAIL` | 1.0 | aprieta | — | rail, railway, freight rail, train, chemin de fer, ferroviair*, ferroviari* **~** disrupt*, shutdown, suspen*, sabotage, derail*, cable theft, halt*, strike*… (+4) (4) |
| `LOG-ROAD` | 1.0 | aprieta | — | bridge, road, roads, highway, route, border, border post, crossing… (+7) **~** clos*, blockade*, blocked, collaps*, cut off, wash* away, washed out, shut… (+10) (5) |
| `LOG-ROAD` | 0.6 | aprieta | — | border, kasumbalesa, frontiere, frontera **~** congest*, queue*, delays, backlog* (4) |
| `FMA-FLOOD` | 0.9 | aprieta | mineral, sector o zona crítica | flood*, flash flood*, cyclone, inondation*, inundacion*, inundac*, ciclone, ciclon… (+3) |
| `FMA-FLOOD` | 1.0 | aprieta | — | flood*, flash flood*, cyclone, inondation*, inundacion*, inundac*, ciclone, ciclon… (+3) **~** mine, mines, mining, mina, minas (5) |
| `FMA-POWER` | 0.9 | aprieta | mineral, sector o zona crítica | power outage*, power cut*, load shedding, hydroelectric shortage, power shortage*, power rationing, delestage, coupure d'electricite… (+2) |
| `REG-EXPORT-BAN` | 0.9 | aprieta | — | ban, bans, embargo, veto, freeze, moratorium, gel, interdiction **~** cobalt, cobalto (3) |
| `REG-EXPORT-LIMIT` | 0.9 | aprieta | — | curb, curbs, quota*, restrictions, controls, cuota*, restriccion* **~** cobalt, cobalto (3) |
| `MKT-PRICE` | 1.0 | aprieta | mineral | price, prices, futures, cours, prix, precio, precios, preco… (+1) **~** surg*, soar*, jump*, spik*, rall*, rebound*, skyrocket*, record high… (+6) (4) |
| `MKT-PRICE` | 1.0 | alivia | mineral | price, prices, futures, cours, prix, precio, precios, preco… (+1) **~** slump*, plung*, plummet*, tumbl*, crash*, collaps*, slid*, sink*… (+4) (4) |
| `DEM-SURGE` | 1.0 | aprieta | — | cobalt shortage, cobalt supply deficit, cobalt deficit, cobalt stockpil*, strategic reserve cobalt, penurie de cobalt, deficit de cobalto, escassez de cobalto |
| `DEM-SURGE` | 1.0 | aprieta | — | to stockpile, stockpiling, strategic reserve*, strategic stockpile*, squeeze, shortage* **~** cobalt, cobalto (5) |
| `DEM-SUBSTITUTE` | 0.9 | alivia | — | cobalt-free batter*, cobalt-free cathode*, batterie sans cobalt, bateria sin cobalto, bateria sem cobalto |
| `DEM-SUBSTITUTE` | 0.6 | alivia | — | lfp batter*, lmfp batter*, lithium iron phosphate, sodium-ion batter*, batterie lfp, bateria lfp, solid state batter* |

## Instrumentos seguidos

| Ticker | Nombre | Tesis | Vínculo | Paper trading |
|---|---|---|---|---|
| ELBM | Electra Battery Materials | Refinería de cobalto en Canadá, fuera de la RDC | 0.6 | sí |
| VALE | Vale | Níquel y cobalto fuera de la RDC; exposición diluida | 0.3 | sí |
| REMX | VanEck Rare Earth & Strategic Metals | Cesta de metales críticos | 0.5 | sí |
| LIT | Global X Lithium & Battery Tech | Cadena de baterías; signo discutible | 0.2 | sí |
| GLNCY | Glencore (ADR) | Gran productor, pero con minas dentro de la RDC | 0.3 | no |
| 603799.SS | Zhejiang Huayou Cobalt (Shanghái) | Refinador chino; no se puede operar en Alpaca | 0.7 | no |

## Fuentes RSS y búsquedas

`northern_miner`, `international_mining`, `mining_technology`, `australian_mining`, `resource_world`, `mining_weekly`, `mining_and_business`, `copper_worldwide`, `rumbo_minero`, `mineria_chilena`, `africanews`, `rfi_english`, `rfi_afrique`, `allafrica`, `bbc_africa`, `club_of_mozambique`, `lusaka_times`, `reliefweb`, `actualite`, `radio_okapi`, `deskeco`, `zambia_monitor`, `splash247`, `loadstar`, `antara`, `mongabay`, `cnbc_commodities`, `oilprice`, `investing`, `gdacs`, `busqueda_cobalt_en1`, `busqueda_cobalt_en2`, `busqueda_cobalt_en3`, `busqueda_cobalt_fr1`, `busqueda_cobalt_fr2`
