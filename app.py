import streamlit as st
import pandas as pd
import zipfile, io, re, folium
from streamlit_folium import st_folium
from PIL import Image, ImageDraw
from docx import Document

st.set_page_config(page_title="AeroKlar - Svensk Drönar-Compliance", layout="wide")
st.title("AeroKlar - Compliance-plattform för svenska drönaroperatörer")
st.caption("Automatiserad bildsortering enligt lagen (2016:319) samt SORA 2.5-riskanalys och Drifthandbok.")

tab1, tab2 = st.tabs(["1. Lantmäteri-tvätten (Bildsortering)", "2. SORA 2.5 Kartmotor & Drifthandbok"])

def extract_xmp(data, tag):
    m = re.search(rf'(?:drone-dji:)?{tag}="([^"]+)"'.encode(), data)
    return float(m.group(1)) if m else None

def check_maritime(lat, lon):
    if lat is None or lon is None:
        return False
    return (55.3 <= lat <= 65.8 and lon >= 18.2) or (55.3 <= lat <= 59.0 and lon <= 12.1)

def create_demos():
    demos = [
        ("DJI_001_Tak_Nadir.jpg", -90.0, 59.4032, 17.9445, 65.0, (46, 125, 50)),
        ("DJI_002_Tomt_Kartering.jpg", -84.5, 59.4038, 17.9455, 80.0, (56, 142, 60)),
        ("DJI_003_Fasad_Sned.jpg", -45.0, 59.4042, 17.9465, 55.0, (245, 166, 35)),
        ("DJI_004_Horisont.jpg", -12.0, 59.4050, 17.9480, 115.0, (211, 47, 47)),
    ]
    out = []
    for name, pitch, lat, lon, alt, col in demos:
        img = Image.new("RGB", (800, 600), color=col)
        d = ImageDraw.Draw(img)
        d.rectangle([250, 200, 550, 400], fill=(230, 230, 230), outline=(20, 20, 20), width=4)
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        xmp = f'<x:xmpmeta><rdf:RDF><rdf:Description drone-dji:GimbalPitchDegree="{pitch}" drone-dji:GpsLatitude="{lat}" drone-dji:GpsLongitude="{lon}" drone-dji:RelativeAltitude="{alt}"/></rdf:RDF></x:xmpmeta>'.encode()
        out.append((name, buf.getvalue() + xmp))
    return out

def make_docx(comp, drone, lat, lon, alt, pop_n, pop_l, air, grb, igrc, arc, sail):
    doc = Document()
    doc.add_heading("DRIFTHANDBOK - SORA 2.5", 0)
    doc.add_paragraph("Genererad via AeroKlar | Underlag för Transportstyrelsen (TSL7865)")
    t = doc.add_table(rows=6, cols=2)
    t.style = "Table Grid"
    rows = [
        ("Operatör", comp),
        ("Luftfartyg", drone),
        ("Koordinater", f"{lat}, {lon}"),
        ("Max höjd / GRB", f"{alt} m / {grb} m"),
        ("SCB Befolkning", f"{pop_n} inv/km2 ({pop_l})"),
        ("SORA 2.5", f"iGRC {igrc} | {arc} | {sail}")
    ]
    for i, (k, v) in enumerate(rows):
        t.cell(i, 0).text = k
        t.cell(i, 1).text = v
    for title, body in [
        ("1. Organisation", f"Accountable Manager hos {comp} ansvarar för efterlevnad."),
        ("2. Kompetens", "Fjärrpiloter innehar giltigt drönarkort."),
        ("3. Tekniska data", f"Operation genomförs med {drone}."),
        ("4. Luftrum", f"{air}. Kontroll mot LFV drönarkarta."),
        ("5. Nödberedskap", "Vid haveri larmas 112 och ATS.")
    ]:
        doc.add_heading(title, level=1)
        doc.add_paragraph(body)
    bio = io.BytesIO()
    doc.save(bio)
    return bio.getvalue()

with tab1:
    st.subheader("Automatisk bildsortering & beskärning enligt lagen (2016:319)")
    c1, c2 = st.columns([2, 1])
    up = c1.file_uploader("Ladda upp drönarbilder (JPG)", type=["jpg", "jpeg"], accept_multiple_files=True)
    c2.write("")
    c2.write("")
    demo = c2.button("Testa med 4 exempelbilder (1-klicks demo)")
    files = [(f.name, f.read()) for f in up] if up else (create_demos() if demo else [])
    if files:
        res, prevs, zbuf = [], [], io.BytesIO()
        with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
            for fn, raw in files:
                p = extract_xmp(raw, "GimbalPitchDegree")
                lat = extract_xmp(raw, "GpsLatitude")
                lon = extract_xmp(raw, "GpsLongitude")
                alt = extract_xmp(raw, "RelativeAltitude")
                sea = check_maritime(lat, lon)
                if p is not None and p <= -75.0 and not sea:
                    stt = "GRÖN (Troligt undantag)"
                    zf.writestr(f"1_GRON/{fn}", raw)
                elif p is not None and -75.0 < p <= -35.0 and not sea:
                    stt = "GUL (Auto-beskuren)"
                    im = Image.open(io.BytesIO(raw))
                    w, h = im.size
                    cr = im.crop((0, int(h * 0.35), w, h))
                    ib = io.BytesIO()
                    cr.save(ib, format="JPEG", quality=95)
                    zf.writestr(f"2_GUL/BESKUREN_{fn}", ib.getvalue())
                    prevs.append((fn, im, cr))
                else:
                    stt = "RÖD (Sjöfartsverket)" if sea else "RÖD (Lantmäteriet)"
                    zf.writestr(f"3_ROD/{fn}", raw)
                res.append({"Filnamn": fn, "Status": stt, "Vinkel": p, "lat": lat, "lon": lon, "Höjd": alt})
            df = pd.DataFrame(res)
            zf.writestr("underlag.csv", df.to_csv(index=False, sep=";").encode("utf-8"))
        st.success(f"Analyserade {len(files)} bilder!")
        colA, colB = st.columns([1.3, 1])
        colA.dataframe(df[["Filnamn", "Status", "Vinkel", "Höjd"]], use_container_width=True)
        colA.download_button("Ladda ner ZIP-paket", zbuf.getvalue(), "AeroKlar.zip", "application/zip", type="primary")
        mdf = df.dropna(subset=["lat", "lon"])
        if not mdf.empty:
            colB.map(mdf)
        if prevs:
            st.divider()
            st.subheader("Förhandsvisning: Auto-beskärning")
            for fn, oi, ci in prevs[:2]:
                x1, x2 = st.columns(2)
                x1.image(oi, caption="Original")
                x2.image(ci, caption="Auto-beskuren")

with tab2:
    st.subheader("SORA 2.5 Kartmotor (SCB + LFV) & Svensk Drifthandbok")
    def scb(lat, lon):
        if 59.25 <= lat <= 59.45 and 17.85 <= lon <= 18.15:
            return 1450, "Tätort (>500 inv/km2)"
        if 57.65 <= lat <= 57.75 and 11.90 <= lon <= 12.05:
            return 1120, "Tätort (>500 inv/km2)"
        if lat >= 62.0:
            return 3, "Glesbygd (<5 inv/km2)"
        return 22, "Landsbygd (<50 inv/km2)"
    cl, cr = st.columns([1.2, 1])
    with cl:
        m = folium.Map(location=[59.4032, 17.9445], zoom_start=11)
        m.add_child(folium.LatLngPopup())
        md = st_folium(m, height=360, width=600)
        slat = round(md["last_clicked"]["lat"], 5) if md and md.get("last_clicked") else 59.4032
        slon = round(md["last_clicked"]["lng"], 5) if md and md.get("last_clicked") else 17.9445
        st.caption(f"Valda koordinater: **{slat}, {slon}**")
    with cr:
        comp = st.text_input("Företagsnamn", "Nordic Drönarmätning AB")
        drone = st.selectbox("Drönarmodell", ["DJI Matrice 350 RTK", "DJI Dock 3 + Matrice 4TD", "DJI Mavic 3 Enterprise"])
        alt = st.slider("Max flyghöjd AGL (m)", 30, 120, 80)
        ctrl = st.checkbox("Inhägnat industriområde (0 obehöriga)")
        air = st.selectbox("Luftrum", ["Okontrollerat luftrum (G-luft)", "Inom kontrollzon (CTR)"])
        pn, pl = (0, "Kontrollerat område") if ctrl else scb(slat, slon)
        igrc, sail = (1, "SAIL I") if pn == 0 else ((2, "SAIL II") if pn < 5 else ((3, "SAIL II (M2)") if pn < 50 else (5, "SAIL III/IV")))
        arc = "ARC-b" if "Okontrollerat" in air else "ARC-c"
        st.info(f"**SCB:** {pn} inv/km2 ({pl})\n\n**Buffer (1:1):** {alt} m\n\n**SORA 2.5:** iGRC {igrc} | {arc} | **{sail}**")
        docx_b = make_docx(comp, drone, slat, slon, alt, pn, pl, air, alt, igrc, arc, sail)
        st.download_button("Ladda ner Drifthandbok (.docx)", docx_b, f"SORA25_{comp.replace(' ', '_')}.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", type="primary")

st.divider()
st.markdown("**Vill du testa AeroKlar på ett skarpt uppdrag?** Kontakta **Zakariya** för demo & pilotavtal.")
