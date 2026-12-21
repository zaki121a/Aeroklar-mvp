import requests
from pyproj import Transformer
from shapely.geometry import shape, Point, mapping
from shapely.ops import transform

to_sweref = Transformer.from_crs("EPSG:4326", "EPSG:3006", always_xy=True)
to_wgs84 = Transformer.from_crs("EPSG:3006", "EPSG:4326", always_xy=True)

SWEDISH_AIRPORTS_CTR = (
    ("Stockholm Arlanda (ESSA)", 59.6519, 17.9186, 15000),
    ("Stockholm Bromma (ESSB)", 59.3544, 17.9417, 10000),
    ("Göteborg Landvetter (ESGG)", 57.6628, 12.2798, 15000),
    ("Malmö Sturup (ESMS)", 55.5363, 13.3762, 12000),
    ("Luleå Kallax (ESPA)", 65.5438, 22.1220, 15000),
    ("Umeå (ESNU)", 63.7918, 20.2828, 10000),
    ("Sundsvall Timrå (ESNN)", 62.5281, 17.4439, 10000),
    ("Visby (ESSV)", 57.6628, 18.3462, 10000),
    ("Linköping SAAB (ESSL)", 58.4061, 15.6806, 10000),
    ("Västerås (ESOW)", 59.5894, 16.6336, 10000),
    ("Örebro (ESOE)", 59.2237, 15.0380, 10000),
    ("Jönköping (ESSJ)", 57.7576, 14.0687, 10000),
    ("Skellefteå (ESNS)", 64.6248, 21.0769, 10000),
    ("Kiruna (ESNQ)", 67.8220, 20.3368, 12000),
    ("Forsmark Kärnkraftverk (Skyddsobjekt/R-område)", 60.4033, 18.1667, 5000),
    ("Oskarshamn Kärnkraftverk (Skyddsobjekt/R-område)", 57.4156, 16.6711, 5000),
    ("Ringhals Kärnkraftverk (Skyddsobjekt/R-område)", 57.2597, 12.1111, 5000),
    ("Älvdalen Skjutfält (ES R05)", 61.4333, 13.8667, 15000),
    ("Vidsel Testområde (ES R01)", 65.8750, 20.1500, 20000),
    ("Tofta Skjutfält Gotland (ES R28)", 57.5000, 18.1500, 8000),
)


def build_buffered_zone(geojson_geom, buffer_m):
    geom_wgs = shape(geojson_geom)
    geom_swe = transform(to_sweref.transform, geom_wgs)
    buffered_swe = geom_swe.buffer(buffer_m)
    buffered_wgs = transform(to_wgs84.transform, buffered_swe)
    return buffered_swe, mapping(buffered_wgs)

def check_airspace_lfv(buffered_swe):
    hits = list()
    for name, alat, alon, radius_m in SWEDISH_AIRPORTS_CTR:
        ax, ay = to_sweref.transform(alon, alat)
        ctr_zone = Point(ax, ay).buffer(radius_m)
        if buffered_swe.intersects(ctr_zone):
            hits.append(name)
    if hits:
        return "ARC-c", f"Inom kontrollzon (CTR/TIZ): {', '.join(hits)} – Kräver samråd med LFV/ATS"
    return "ARC-b", "Okontrollerat luftrum (G-luft) utanför flygplatsens kontrollzon (LFV)"

def check_maritime_exact(lat, lon):
    if lat is None or lon is None:
        return False, "Saknar GPS"
    try:
        x, y = to_sweref.transform(lon, lat)
        bbox = f"{x - 500},{y - 500},{x + 500},{y + 500},EPSG:3006"
        scb_url = "https://" + "geodata.scb.se/geoserver/stat/wfs"
        params = {
            "service": "WFS",
            "version": "1.1.0",
            "request": "GetFeature",
            "typeName": "stat:DeSO_2025",
            "outputFormat": "application/json",
            "bbox": bbox
        }
        resp = requests.get(scb_url, params=params, timeout=5)
        if resp.status_code == 200:
            features = resp.json().get("features", list())
            if not features:
                return True, "Sjöterritorium / Hav (utanför landpolygon – Sjöfartsverket)"
            pt = Point(x, y)
            on_land = any(shape(f.get("geometry")).contains(pt) for f in features)
            if not on_land:
                return True, "Kustlinje / Vattenområde (< 500 m från strand – Sjöfartsverket)"
            return False, "Landterritorium (Lantmäteriet)"
    except Exception:
        pass
    return False, "Landterritorium (Reservkontroll)"

def get_scb_population_for_zone(buffered_swe):
    try:
        minx, miny, maxx, maxy = buffered_swe.bounds
        bbox = f"{minx - 500},{miny - 500},{maxx + 500},{maxy + 500},EPSG:3006"
        scb_url = "https://" + "geodata.scb.se/geoserver/stat/wfs"
        params = {
            "service": "WFS",
            "version": "1.1.0",
            "request": "GetFeature",
            "typeName": "stat:befolkning_1km_2025",
            "outputFormat": "application/json",
            "bbox": bbox
        }
        resp = requests.get(scb_url, params=params, timeout=6)
        if resp.status_code == 200:
            data = resp.json()
            features = data.get("features", list())
            if not features:
                return 0, "Obefolkat / Vatten (0 inv/km² – SCB 2025)"
            max_pop = 0
            intersecting_cells = 0
            for feat in features:
                cell_geom = shape(feat.get("geometry"))
                if buffered_swe.intersects(cell_geom):
                    intersecting_cells += 1
                    val = feat.get("properties", dict()).get("beftotalt", 0)
                    if isinstance(val, (int, float)) and val > max_pop:
                        max_pop = int(val)
            return max_pop, f"SCB 2025 Officiell 1km-ruta ({intersecting_cells} rutor längs rutten, ref: 2025-12-31)"
    except Exception:
        pass
    return None, "Kunde inte nå SCB WFS"

def evaluate_fast_track(buffered_swe, pop_density, size_idx, arc, alt, is_controlled):
    minx, miny, maxx, maxy = buffered_swe.bounds
    approx_length = max(0, int(max(maxx - minx, maxy - miny) - (2 * alt)))

    if is_controlled and alt <= 120 and size_idx <= 1:
        return (
            "STS-01 (0 dagars väntetid – Endast deklaration)",
            "Uppdraget ryms inom Standardscenario STS-01! Ni behöver ingen SORA-ansökan. Skicka in en elektronisk STS-deklaration till Transportstyrelsen och flyg imorgon.",
            None
        )
    if pop_density < 5 and alt <= 120 and approx_length <= 2000 and size_idx <= 1 and arc == "ARC-b":
        return (
            "STS-02 (0 dagars väntetid – BVLOS deklaration)",
            f"Uppdraget ryms inom Standardscenario STS-02 (BVLOS i glesbygd, rutt ca {approx_length} m)! Kräver endast deklaration – 0 dagars handläggningskö.",
            None
        )
    if pop_density < 50 and arc == "ARC-b" and size_idx <= 1:
        tip = "Snabbspårstips: Om ni kortar rutten till under 2 000 m och flyger i glesbygd (< 5 inv/km²) slipper ni ansökan helt via STS-02."
        return (
            "PDRA-G01 (Snabbspår – Fördefinierad riskanalys)",
            "Använd EASA:s färdiga mall PDRA-G01 i stället för full SORA 2.5. Kapar handläggningstiden och myndighetens granskningsavgift markant.",
            tip
        )

    tips = list()
    if alt > 50:
        tips.append(f"Sänk flyghöjden från {alt} m till 45 m för att krympa markbufferten (Ground Risk Buffer) och potentiellt sänka SAIL-nivån.")
    if not is_controlled:
        tips.append("Om området kan spärras av / hägnas in (0 obehöriga på marken) sjunker risken omedelbart till SAIL I / STS-01.")
    if arc == "ARC-c":
        tips.append("Rutten ligger inom flygplatsens kontrollzon (CTR). Flytta rutten utanför CTR-gränsen för att slippa samråd med LFV/ATS.")

    tip_text = " | ".join(tips) if tips else "Underlaget är optimerat för lägsta möjliga SAIL-nivå i zonen."
    return (
        "Full SORA 2.5 (Specifik kategori)",
        "Uppdraget kräver en fullständig SORA 2.5-ansökan. Använd ert genererade TSL7865- och Drifthandbokspaket för att komma in i kön utan kompletteringsvändor.",
        tip_text
    )

def calculate_sora25_full(pop_density, size_idx, arc):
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

    oso_list = get_oso_requirements(sail)
    return igrc, sail, oso_list

def get_oso_requirements(sail):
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
        ("Forsmark Kärnkraftverk (Skyddsobjekt/R-område)", 60.4033, 18.1667, 5000),
        ("Oskarshamn Kärnkraftverk (Skyddsobjekt/R-område)", 57.4156, 16.6711, 5000),
        ("Ringhals Kärnkraftverk (Skyddsobjekt/R-område)", 57.2597, 12.1111, 5000),
        ("Älvdalen Skjutfält (ES R05)", 61.4333, 13.8667, 15000),
        ("Vidsel Testområde (ES R01)", 65.8750, 20.1500, 20000),
        ("Tofta Skjutfält Gotland (ES R28)", 57.5000, 18.1500, 8000),

)
