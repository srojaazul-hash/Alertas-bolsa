"""Los 10 artículos sintéticos de la v1, sin tocar. Cada uno fija un bug histórico.

Los comentarios hablan de puntuaciones y "Path A/B" de la v1; lo que se exige hoy está
en `tests/test_deteccion.py`.
"""

from datetime import datetime, timedelta, timezone


def build_test_articles() -> list:
    """Construye los 9 artículos sintéticos con `pub_date` en runtime."""
    now = datetime.now(timezone.utc)
    return [
        # --- Artículo 1: Path A YES esperado ---
        {
            "title": "Armed conflict near Kolwezi halts cobalt mining operations in DRC",
            "body": (
                "An armed conflict erupted overnight in the Lualaba province near Kolwezi, "
                "forcing major cobalt mining sites in the DRC Copperbelt to suspend operations. "
                "Militia attack reports from Katanga indicate that several mine sites in "
                "Lubumbashi and Fungurume were targeted. Cobalt production at Tenke Fungurume "
                "is on hold and cobalt supply is severely affected. Industry analysts warn that "
                "the cobalt market will tighten in coming weeks as security forces struggle to "
                "restore order. The rebel attack on a mine in Lualaba is the worst incident in "
                "months and threatens battery-grade cobalt feedstock destined for refineries. "
                "Workers on strike were not involved; this is purely a security incident mine event."
            ),
            "url": "https://test.local/article-1-drc-conflict",
            "pub_date": now,
            "source_name": "northern_miner",
            "lang": "en",
        },
        # --- Artículo 2: Path A NO esperado (falso positivo) ---
        {
            "title": "Workers on strike at Cobalt Chocolatiers factory in Lubumbashi",
            "body": (
                "Employees at the Cobalt Chocolatiers confectionery plant in Lubumbashi launched "
                "a mining strike — pun intended by union leaders — to demand better working "
                "conditions in the chocolate factory. The artisanal sweets producer, whose brand "
                "trades on the 'cobalt' name purely for marketing reasons, has nothing to do with "
                "actual cobalt mining. The workers on strike will return after wage negotiations. "
                "Cobalt Chocolatiers operations are suspended only on the production line for "
                "pralines. The dispute does not affect any mine or cobalt feedstock supply. "
                "Local press in Katanga emphasised the symbolic naming and the fact that no "
                "cobalt market disruption is expected."
            ),
            "url": "https://test.local/article-2-chocolate-strike",
            "pub_date": now,
            "source_name": "allafrica",
            "lang": "en",
        },
        # --- Artículo 3: Path B x1.5 esperado ---
        {
            "title": "China cobalt refining capacity faces feedstock tightness, analysts warn",
            "body": (
                "Chinese cobalt refiners including Huayou Cobalt and Jiangxi Cobalt are seeing "
                "tighter feedstock availability, according to a new supply chain analysis. The "
                "report highlights how China's processing capacity dominates the global battery "
                "metals landscape, with critical mineral flows still routed through Zhejiang and "
                "Guangdong refineries. Downstream processing of cathode material relies on stable "
                "concentrate shipments, and any slowdown in raw material supply would reverberate "
                "through the EV supply chain. Industry observers note that cobalt shortage signals "
                "are visible across precursor producers, and that strategic reserve discussions "
                "in Beijing point to growing concern about hydrometallurgy bottlenecks. Offtake "
                "agreements with African suppliers remain the dominant route for upstream feedstock."
            ),
            "url": "https://test.local/article-3-china-feedstock",
            "pub_date": now,
            "source_name": "mining_technology",  # ex-mining_com_cobalt (eliminada en audit 2026-05-17)
            "lang": "en",
        },
        # --- Artículo 4: Path B x0.0 esperado (semiconductores) ---
        {
            "title": "Semiconductor supply chain stress mirrors past cobalt shortage episodes",
            "body": (
                "Analysts at a Sulawesi-based research firm note that the current semiconductor "
                "supply chain crunch in Indonesia resembles, in structure only, the cobalt shortage "
                "of 2022. Their report focuses entirely on chip fabrication, wafer feedstock, and "
                "the downstream processing of silicon. Critical mineral discussions in the paper "
                "refer to gallium and germanium, not battery metals. Mention of a refinery here "
                "refers to a silicon refinery, not a cobalt or nickel facility. The cathode material "
                "comparison is purely rhetorical; the authors stress that no cobalt feedstock or "
                "concentrate shipment issue is at play. Investors should not confuse this with raw "
                "material supply tightness in actual cobalt markets. The Indonesian government's "
                "strategic reserve plans target chips, not minerals."
            ),
            "url": "https://test.local/article-4-semiconductors",
            "pub_date": now,
            "source_name": "mongabay",
            "lang": "en",
        },
        # --- Artículo 5: Sin Gemini esperado ---
        {
            "title": "Indonesian nickel-cobalt output rises modestly at Morowali",
            "body": (
                "Indonesia's HPAL operations at Morowali reported a modest uptick in production "
                "this quarter. The Sulawesi facility, part of IMIP, continues steady output of "
                "intermediate products. Local officials in Halmahera confirmed no disruptions at "
                "Weda Bay. A cobalt supply deficit headline cited by one trader earlier this month "
                "appears to have been overstated. Markets reacted with little volatility and "
                "industry watchers see this as routine reporting rather than a flag. No strike, "
                "no closure, no regulatory action has been announced at the site."
            ),
            "url": "https://test.local/article-5-routine-indonesia",
            "pub_date": now,
            "source_name": "antara_business",
            "lang": "en",
        },
        # --- Artículo 6: Fix A — múltiples ocurrencias ---
        # Primera mención de "mining strike" negada por "cancelled". Las
        # posteriores son activas y reales. Pre-fix: score atenuado ×0.15.
        # Post-fix: la mejor ocurrencia no-negada gana → score completo.
        {
            "title": "Mining strike resumes at Tenke Fungurume after July truce",
            "body": (
                "The mining strike at Tenke Fungurume that was cancelled in July "
                "has resumed. A new mining strike began this morning in the "
                "Lualaba province. Workers at Mutanda have joined a new mining strike "
                "to demand wage revisions tied to the cobalt price spike. Cobalt "
                "production in the DRC Copperbelt is severely affected and union "
                "leaders confirm the mining strike will continue indefinitely until "
                "operators return to the negotiation table. Industry sources in "
                "Kolwezi describe the situation as the worst labor disruption in "
                "the cobalt sector this year."
            ),
            "url": "https://test.local/article-6-negation-recovery",
            "pub_date": now,
            "source_name": "northern_miner",
            "lang": "en",
        },
        # --- Artículo 7: Fix B — falsos positivos localizados ---
        # 'coup de grace' (FP figurativo) Y 'military takeover' (real) en el
        # mismo texto. Pre-fix: el FP anulaba toda la categoría GEO-COUP del
        # artículo. Post-fix: solo la ocurrencia dentro del patrón FP se descarta.
        {
            "title": "DRC president orders military takeover of artisanal cobalt sector",
            "body": (
                "The coup de grace for the informal mining sector came when president "
                "Tshisekedi ordered a sweeping military takeover of irregular sites "
                "in Lualaba province. The armed conflict that has plagued cobalt "
                "mining in the DRC Copperbelt entered a new phase as government forces "
                "moved into Kolwezi and Likasi. A mine attack near Tenke Fungurume was "
                "repelled this week according to security incident mine reports. "
                "Industry analysts in Lubumbashi describe the situation as the worst "
                "security disruption in the cobalt sector in five years, with "
                "production at multiple sites suspended on security grounds."
            ),
            "url": "https://test.local/article-7-fp-localization",
            "pub_date": now,
            "source_name": "northern_miner",
            "lang": "en",
        },
        # --- Artículo 8: Fix C — filtro residual post-multiplicadores ---
        # "vessel shortage" (LOG-VESSEL, peso 3.0) en northern_miner (cred 0.85):
        #   sin geo específico (×1.0) × LOG-VESSEL (×1.3) × 0.85 = 3.315 → pasa 3.0
        #   negado (cancelled) ×0.15 = 0.497
        #   pub_date hace 4 días, LOG-* > 72h ×0.30 = 0.149
        #   solo geo genérico "africa" ×0.40 = 0.060
        # Pre-fix C: hit emitido con score 0.06 (ruido en aggregate_scores).
        # Post-fix C: hit descartado por el segundo umbral (< 1.0).
        {
            "title": "Vessel shortage concerns cancelled by African shipping authorities",
            "body": (
                "Industry sources have cancelled the vessel shortage warnings "
                "issued last week regarding cobalt market exports. Africa-wide "
                "carriers confirm operations across the continent will resume "
                "as normal in the coming days, with no further vessel shortage "
                "expected at this stage."
            ),
            "url": "https://test.local/article-8-residue-filter",
            "pub_date": now - timedelta(days=4),
            "source_name": "northern_miner",
            "lang": "en",
        },
        # --- Artículo 9: Fix D — negación invierte signo en DEM-SUBSTITUTE ---
        # "lfp battery" (DEM-SUBSTITUTE, peso -3.0) negado por "not". Mención
        # de DRC para que el score supere el umbral 1.0 post-fix C:
        #   3.0 × 1.80 (GEO-01) × 1.5 (DEM-SUBSTITUTE) × 1.00 = 8.10
        #   negado ×0.15 = 1.215 → pasa el umbral 1.0
        # Pre-fix D: sign = -1 → -1.215 (señal NEGATIVA incorrecta: "LFP no
        #   reemplaza cobalto" interpretado como bajada de demanda).
        # Post-fix D: sign = +1 (weight<0 AND negated) → +1.215 (señal POSITIVA
        #   correcta para la demanda de cobalto).
        # NB: este test está calibrado al filo del umbral 1.0. Necesita una
        # fuente con credibilidad=1.00 para que el cálculo de arriba se
        # mantenga (con cred=0.85 el hit cae bajo el umbral y desaparece).
        # Se usa `gdacs` (cred 1.00) por estabilidad — el source_name es
        # incidental al test, lo que importa es la rama del scoring.
        {
            "title": "LFP batteries have not replaced cobalt in EV markets, DRC analysts confirm",
            "body": (
                "Despite years of speculation, lfp battery technology has not "
                "displaced cobalt-based chemistries in premium EV segments. "
                "Industry observers in the DRC Copperbelt confirm that lfp "
                "battery adoption has not eliminated cobalt requirements. "
                "Analysts in Kolwezi say lfp battery shift forecasts have not "
                "materialized at the scale predicted by 2023 reports."
            ),
            "url": "https://test.local/article-9-dem-negation-inversion",
            "pub_date": now,
            "source_name": "gdacs",
            "lang": "en",
        },
        # --- Artículo 10: Cobertura keyword militar deployment ---
        # Gap encontrado en audit forense de NewsAPI (2026-05-17). Un artículo real
        # de The Conversation Africa decía: "DRC is sending in the military to guard
        # mines and critical minerals. Will it be enough?". El sistema tenía anchor
        # ("critical mineral") + geo (GEO-01) OK pero NINGÚN keyword del dictionary
        # cubría despliegue militar preventivo (sólo ataques activos / coup).
        # Tras añadir keywords "military deployment", "military to guard mines",
        # "militarization of mines", "soldiers deployed" (en EN/FR/ES/PT), este
        # tipo de señal puntua correctamente. Este test bloquea regresión: si los
        # keywords se eliminan accidentalmente, hits caería a 0.
        # Esperado: hits>=3, max_score>=10, path=A (max_score>=8 trigger Gemini Path A)
        {
            "title": "DRC sends in the military to guard cobalt mines after rebel threats in Kolwezi",
            "body": (
                "Kinshasa announced today that military deployment to the Kolwezi region "
                "would begin immediately. The military to guard mines initiative aims to "
                "protect strategic cobalt assets in the DRC Copperbelt. Soldiers deployed "
                "to key production sites in Lualaba province will safeguard critical "
                "minerals output amid escalating instability. Industry analysts in "
                "Lubumbashi confirm the militarization of mines is unprecedented and "
                "signals heightened supply chain risk for cobalt-dependent markets."
            ),
            "url": "https://test.local/article-10-military-deployment",
            "pub_date": now,
            "source_name": "northern_miner",
            "lang": "en",
        },
    ]
