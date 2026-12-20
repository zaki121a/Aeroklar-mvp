import streamlit as st
import pandas as pd
import zipfile, io, re, folium
from streamlit_folium import st_folium
from PIL import Image, ImageDraw
from docx import Document

st.set_page_config(page_title="AeroKlar - Svensk Drönar-Compliance", layout="wide")
st.title("AeroKlar - Compliance-plattform för svenska drönaroperatörer")
st.caption("Automatiserad bildsortering enligt lagen (2016:319) samt SORA 2.5-riskanalys och Drifthandbok.")

tab1, tab2 = st.tabs(("1. Lantmäteri-tvätten (Bildsortering)", "2. SORA 2.5 Kartmotor & Drifthandbok"))

def extract_xmp(data, tag):
    m = re.search(rf'(?:drone-dji:)?{tag}="([^"]+)"'.encode(), data)
    return float(m.group(1)) if m else None

def check_maritime(lat, lon):
    if lat is None or lon is None:
        return False
    return (55.3 <= lat <= 65.8 and lon >= 18.2) or (55.3 <= lat <= 59.0 and lon <= 12.1)

def create_demos():
    demos = (
        ("DJI_001_Tak_Nadir.jpg", -90.0, 59.4032, 17.9445, 65.0, (46, 125, 50)),
        ("DJI_002_Tomt_Kartering.jpg", -84.5, 59.4038, 17.9455, 80.0, (56, 142, 60)),
        ("DJI_003_Fasad_Sned.jpg", -45.0, 59.4042, 17.9465, 55.0, (245, 166, 35)),
        ("DJI_004_Horisont.jpg", -12.0, 59.4050, 17.9480, 115.0, (211, 47, 47)),
    )
    out = list()
    for name, pitch, lat, lon, alt, col in demos:
        img = Image.new("RGB", (800, 600), color=col)
        d = ImageDraw.Draw(img)
        d.rectangle((250, 200, 550, 400), fill=(230, 230, 230), outline=(20, 20, 20), width=4)
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        xmp = f'<x:xmpmeta><rdf:RDF><rdf:Description drone-dji:GimbalPitchDegree="{pitch}" drone-dji:GpsLatitude="{lat}" drone-dji:GpsLongitude="{lon}" drone-dji:RelativeAltitude="{alt}"/></rdf:RDF></x:xmpmeta>'.encode()
        out.append((name, buf.getvalue() + xmp))
    return out

def make_docx(comp, drone, lat, lon, alt, pop_n, pop_l, air, grb, igrc, arc, sail):
    doc = Document()
    doc.add_heading("DRIFTHANDBOK - SORA 2.5", 0)
    doc.add_paragraph("Genererad via AeroKlar | Underlag för Transportstyrelsen (TSL7865 / EASA Form 208)")
    t = doc.add_table(rows=6, cols=2)
    t.style = "Table Grid"
    rows = (
        ("Operatör", comp),
        ("Luftfartyg", drone),
        ("Koordinater (WGS84)", f"{lat}, {lon}"),
        ("Max höjd / Ground Risk Buffer", f"{alt} m AGL / {grb} m (1:1-regeln)"),
        ("SCB Befolkningstäthet", f"{pop_n} inv/km2 ({pop_l})"),
        ("SORA 2.5 Riskprofil", f"iGRC {igrc} | {arc} | {sail}")
    )
    for i, (k, v) in enumerate(rows):
        t.cell(i, 0).text = k
        t.cell(i, 1).text = v
    for title, body in (
        ("1. Organisation och ansvar", f"Accountable Manager hos {comp} ansvarar för efterlevnad av EU-förordning 2019/947."),
        ("2. Kompetens och utbildning", "Samtliga fjärrpiloter innehar giltigt drönarkort (A1/A3 samt A2/STS)."),
        ("3. Tekniska specifikationer", f"Operation genomförs med {drone} med aktiv geofencing och höjdspärr."),
        ("4. Underhåll och luftvärdighet", "Förebyggande underhåll av propellrar och batterier dokumenteras i underhållslogg."),
        ("5. Luftrum och samordning", f"{air}. Kontroll mot LFV drönarkarta och NOTAM genomförs före varje flygning."),
        ("6. Nödberedskapsplan (ERP)", "Vid haveri eller personskada larmas 112 och lokal flygtrafikledning (ATS) omedelbart.")
    ):
        doc.add_heading(title, level=1)
        doc.add_paragraph(body)
    bio = io.BytesIO()
    doc.save(bio)
    return bio.getvalue()
with tab1:
    st.subheader("Automatisk bildsortering & beskärning enligt lagen (2016:319)")
    c1, c2 = st.columns((2, 1))
    up = c1.file_uploader("Ladda upp drönarbilder (JPG/JPEG)", type=("jpg", "jpeg"), accept_multiple_files=True)
    c2.write("")
    c2.write("")
    demo = c2.button("Testa med 4 exempelbilder (1-klicks demo)")
    files = list((f.name, f.read()) for f in up) if up else (create_demos() if demo else list())
    if files:
        res, prevs, zbuf = list(), list(), io.BytesIO()
        with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
            for fn, raw in files:
                p = extract_xmp(raw, "GimbalPitchDegree")
                lat = extract_xmp(raw, "GpsLatitude")
                lon = extract_xmp(raw, "GpsLongitude")
                alt = extract_xmp(raw, "RelativeAltitude")
                sea = check_maritime(lat, lon)
                if p is not None and p <= -75.0 and not sea:
                    stt = "GRÖN (Troligt undantag)"
                    zf.writestr(f"1_GRON_Leveransklara/{fn}", raw)
                elif p is not None and -75.0 < p <= -35.0 and not sea:
                    stt = "GUL (Auto-beskuren)"
                    im = Image.open(io.BytesIO(raw))
                    w, h = im.size
                    cr = im.crop((0, int(h * 0.35), w, h))
                    ib = io.BytesIO()
                    cr.save(ib, format="JPEG", quality=95)
                    zf.writestr(f"2_GUL_AutoBeskurna/BESKUREN_{fn}", ib.getvalue())
                    prevs.append((fn, im, cr))
                else:
                    stt = "RÖD (Sjöfartsverket)" if sea else "RÖD (Lantmäteriet)"
                    zf.writestr(f"3_ROD_Ansokan/{fn}", raw)
                res.append({"Filnamn": fn, "Status": stt, "Vinkel": p, "lat": lat, "lon": lon, "Höjd": alt})
            df = pd.DataFrame(res)
            zf.writestr("ansokningsunderlag.csv", df.to_csv(index=False, sep=";").encode("utf-8"))
        st.success(f"Analyserade {len(files)} bilder!")
        colA, colB = st.columns((1.3, 1))
        colA.dataframe(df.loc[:, ("Filnamn", "Status", "Vinkel", "Höjd")], use_container_width=True)
        colA.download_button("Ladda ner ZIP-paket (Sorterade mappar + CSV)", zbuf.getvalue(), "AeroKlar_Leveranspaket.zip", "application/zip", type="primary")
        mdf = df.dropna(subset=("lat", "lon"))
        if not mdf.empty:
            colB.map(mdf)
        if prevs:
            st.divider()
            st.subheader("Förhandsvisning: Auto-beskärning")
            for fn, oi, ci in prevs[:2]:
                x1, x2 = st.columns(2)
                x1.image(oi, caption=f"Original: {fn}", use_container_width=True)
                x2.image(ci, caption=f"Auto-beskuren: {fn}", use_container_width=True)

with tab2:
    st.subheader("SORA 2.5 Kartmotor (SCB + LFV) & Svensk Drifthandbok")

    def scb(lat, lon):
        if 59.25 <= lat <= 59.45 and 17.85 <= lon <= 18.15:
            return 1450, "Tätort / Storstad (< 5 000 inv/km²)"
        if 57.65 <= lat <= 57.75 and 11.90 <= lon <= 12.05:
            return 1120, "Tätort / Storstad (< 5 000 inv/km²)"
        if 59.10 <= lat <= 59.60 and 17.50 <= lon <= 18.50:
            return 85, "Förort / Småort (< 500 inv/km²)"
        if lat >= 62.0:
            return 3, "Glesbygd (< 5 inv/km²)"
        return 22, "Landsbygd (< 50 inv/km²)"

    def calculate_sora25(pop_density, size_idx, arc):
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
            sail = "SAIL V / VI (Kräver certifierad drönare)"
        return igrc, sail

    if "lat" not in st.session_state:
        st.session_state.lat = 59.4032
        st.session_state.lon = 17.9445

    cl, cr = st.columns((1.2, 1))
    with cr:
        comp = st.text_input("Företagsnamn", "Nordic Drönarmätning AB")
        drone = st.text_input("Drönarmodell (Valfri tillverkare/modell)", "T.ex. DJI Matrice 350, AIROLIT, Skydio eller egenbyggd")
        size_options = (
            "< 1 meter (t.ex. Mavic 3, Skydio X10, mindre multikopter)",
            "1 – 3 meter (t.ex. Matrice 350, AIROLIT, mellanstor VTOL)",
            "> 3 meter (t.ex. Wingcopter 198, tunga lyftdrönare)"
        )
        drone_size = st.selectbox("Drönarens största dimension (SORA 2.5)", size_options)
        size_idx = size_options.index(drone_size)

        alt = st.slider("Max flyghöjd AGL (m)", 30, 120, 80)
        ctrl = st.checkbox("Inhägnat industriområde (0 obehöriga på marken)")
        air = st.selectbox("Luftrum (LFV)", ("Okontrollerat luftrum (G-luft)", "Inom kontrollzon (CTR)"))

    with cl:
        st.markdown("**1. Klicka på kartan för att placera din flygzon:**")
        m = folium.Map(location=(st.session_state.lat, st.session_state.lon), zoom_start=12, attr="© OpenStreetMap")

        folium.Marker((st.session_state.lat, st.session_state.lon), tooltip="Vald startplats").add_to(m)
        folium.Circle(
            location=(st.session_state.lat, st.session_state.lon),
            radius=alt,
            color="red",
            fill=True,
            fill_opacity=0.2,
            tooltip=f"Ground Risk Buffer ({alt} m)"
        ).add_to(m)
        m.add_child(folium.LatLngPopup())
        md = st_folium(m, height=380, width=600)
        if md and md.get("last_clicked"):
            st.session_state.lat = round(md.get("last_clicked").get("lat"), 5)
            st.session_state.lon = round(md.get("last_clicked").get("lng"), 5)
            st.rerun()
        st.caption(f"Valda koordinater: **{st.session_state.lat}, {st.session_state.lon}** (Röd cirkel = {alt} m Ground Risk Buffer)")

    with cr:
        pn, pl = (0, "Kontrollerat område (0 inv/km²)") if ctrl else scb(st.session_state.lat, st.session_state.lon)
        arc = "ARC-b" if "Okontrollerat" in air else "ARC-c"
        igrc, sail = calculate_sora25(pn, size_idx, arc)
        short_size = drone_size.split(" (")[0]

        st.info(
            f"**SCB Befolkning:** {pn} inv/km² ({pl})\n\n"
            f"**Drönarklass:** {short_size}\n\n"
            f"**Ground Risk Buffer (1:1):** {alt} m\n\n"
            f"**Officiell SORA 2.5 Profil:** iGRC {igrc} | {arc} | **{sail}**"
        )

        docx_b = make_docx(comp, f"{drone} ({short_size})", st.session_state.lat, st.session_state.lon, alt, pn, pl, air, alt, igrc, arc, sail)
        st.download_button(
            "Ladda ner Drifthandbok + SORA 2.5 (.docx)",
            docx_b,
            f"SORA25_{comp.replace(' ', '_')}.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            type="primary"
        )

st.divider()
st.markdown("**Vill du testa AeroKlar på ett skarpt uppdrag?** Kontakta **zakariya.osman12@outlook.com** för demo & pilotavtal.")
