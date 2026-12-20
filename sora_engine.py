import requests
from pyproj import Transformer

# Omvandlar WGS84 (lat, lon) till svenskt SWEREF 99 TM (EPSG:3006)
to_sweref = Transformer.from_crs("EPSG:4326", "EPSG:3006", always_xy=True)

def get_scb_population_live(lat, lon, buffer_m=80):
    """Hämtar exakt befolkning från SCB:s WFS-tjänst (stat:befolkning_1km_2025) runt koordinaten."""
    try:
        x, y = to_sweref.transform(lon, lat)
        # Söker i en box som täcker flygzonen + 500m marginal för att garanterat träffa 1km-rutan
        margin = max(buffer_m, 500)
        bbox = f"{x - margin},{y - margin},{x + margin},{y + margin},EPSG:3006"
        
        url = "https://geodata.scb.se/geoserver/stat/wfs"
        params = {
            "service": "WFS",
            "version": "1.1.0",
            "request": "GetFeature",
            "typeName": "stat:befolkning_1km_2025",
            "outputFormat": "application/json",
            "bbox": bbox
        }
        resp = requests.get(url, params=params, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            features = data.get("features", list())
            if not features:
                return 0, "Obefolkat / Vatten (0 inv/km² – SCB 2025)"
            
            # Hämta högsta befolkningstalet bland de berörda 1x1 km-rutorna
            max_pop = 0
            for feat in features:
                props = feat.get("properties", dict())
                # SCB använder vanligen kolumnnamnet 'beftot' eller 'pop'
                val = props.get("beftot") or props.get("pop") or props.get("befolkning") or 0
                if isinstance(val, (int, float)) and val > max_pop:
                    max_pop = int(val)
            return max_pop, f"SCB 2025 Officiell 1km-ruta ({len(features)} rutor analyserade)"
    except Exception:
        pass
    return None, "Kunde inte nå SCB WFS – kontrollera nätverk"

def calculate_sora25_full(pop_density, size_idx, arc):
    """Beräknar iGRC, SAIL och samtliga 24 OSO-krav enligt EASA SORA 2.5."""
    igrc_matrix = (
        (1, 2, 3),
        (2, 3, 4),
        (3, 4, 5),
        (4, 5, 6),
        (5, 6, 7)
    )
    if pop_density == 0:
        pop_idx = 0
    elif pop_density < 5:
        pop_idx = 1
    elif pop_density < 50:
        pop_idx = 2
    elif pop_density < 500:
        pop_idx = 3
    else:
        pop_idx = 4

    igrc = igrc_matrix[pop_idx][size_idx]

    if igrc <= 2:
        sail = "SAIL I" if arc == "ARC-b" else "SAIL II"
    elif igrc == 3:
        sail = "SAIL II"
    elif igrc == 4:
        sail = "SAIL III"
    elif igrc == 5:
        sail = "SAIL IV"
    else:
        sail = "SAIL V / VI"

    # Genererar robusthetsnivå (O = Optional, L = Low, M = Medium, H = High) för OSO #01 - #24
    oso_list = get_oso_requirements(sail)
    return igrc, sail, oso_list

def get_oso_requirements(sail):
    """Returnerar de 24 OSO-kraven (Operational Safety Objectives) anpassade efter SAIL-nivå."""
    is_sail1 = "SAIL I" in sail and "II" not in sail and "III" not in sail
    is_sail2 = "SAIL II" in sail and "III" not in sail
    
    lvl_std = "Låg (Low)" if (is_sail1 or is_sail2) else "Medel (Medium)"
    lvl_high = "Frivillig (O)" if is_sail1 else ("Låg (Low)" if is_sail2 else "Medel (Medium)")

    return (
        ("OSO #01", "Säkerställ att operatören är kompetent och har rätt organisation", lvl_std),
        ("OSO #02", "UAS tillverkat av kompetent och/eller verifierad aktör", lvl_high),
        ("OSO #03", "UAS underhålls av kompetent och/eller verifierad personal", lvl_std),
        ("OSO #04", "UAS utvecklat enligt erkända designstandarder", lvl_high),
        ("OSO #05", "UAS är konstruerat och testat för säker drift i avsedd miljö", lvl_high),
        ("OSO #06", "C2-länkens prestanda är lämplig för operationen", lvl_std),
        ("OSO #07", "Inspektion av UAS före flygning (Pre-flight check)", lvl_std),
        ("OSO #08", "Drifthandbok (Operations Manual) är framtagen och validerad", lvl_std),
        ("OSO #09", "Fjärrpiloten är utbildad och har rätt kompetens för uppdraget", lvl_std),
        ("OSO #10", "Säker återhämtning vid tekniskt fel (Safe recovery from technical issue)", lvl_high),
        ("OSO #11", "Procedurer för hantering av försämring i externa system (t.ex. GPS)", lvl_std),
        ("OSO #12", "UAS är utformat för att hantera försämring i externa system", lvl_high),
        ("OSO #13", "Externa tjänster som stöder UAS-driften är tillräckliga", lvl_std),
        ("OSO #14", "Drifthandbok innehåller procedurer för ogynnsamma driftsförhållanden", lvl_std),
        ("OSO #15", "Fjärrpiloten är tränad i att hantera ogynnsamma förhållanden", lvl_std),
        ("OSO #16", "Samordning mellan besättning (Multi-crew coordination)", lvl_std),
        ("OSO #17", "Fjärrpiloten är i god fysisk och mental form (Fit to fly)", lvl_std),
        ("OSO #18", "Automatiskt skydd av flygväg (Flight envelope protection)", lvl_high),
        ("OSO #19", "Säker hantering av mänskliga fel (Human error)", lvl_std),
        ("OSO #20", "Utvärdering av mänskliga faktorer (Human Factors)", lvl_high),
        ("OSO #21", "Drifthandbok täcker ogynnsamma miljöförhållanden (väder/vind)", lvl_std),
        ("OSO #22", "Fjärrpiloten är tränad för ogynnsamma miljöförhållanden", lvl_std),
        ("OSO #23", "Miljöförhållanden för säker drift är definierade och mätbara", lvl_std),
        ("OSO #24", "UAS är konstruerat och kvalificerat för ogynnsamma miljöförhållanden", lvl_high),
    )
