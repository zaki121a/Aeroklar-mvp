import streamlit as st
import pandas as pd
import numpy as np
import cv2
import zipfile, io, re, folium
from folium.plugins import Draw
from streamlit_folium import st_folium
from PIL import Image, ImageDraw
from sora_engine import build_buffered_zone, check_airspace_lfv, get_scb_population_for_zone, calculate_sora25_full
from doc_generator import generate_full_application_zip

st.set_page_config(page_title="AeroKlar V2 - Svensk Drönar-Compliance", layout="wide")
st.title("AeroKlar – Compliance-plattform för svenska drönaroperatörer")
st.caption("Skarp V2-motor: Automatisk bildsortering & GDPR-blur + SCB 2025 Geodata, LFV-luftrum & TSL7865-ansökan.")

tab1, tab2 = st.tabs(("1. Lantmäteri-tvätten & GDPR-blur", "2. SORA 2.5 Kartmotor & TSL7865-paket"))

def extract_xmp(data, tag):
    m = re.search(rf'(?:drone-dji:)?{tag}="([^"]+)"'.encode(), data)
    return float(m.group(1)) if m else None

def check_maritime(lat, lon):
    if lat is None or lon is None:
        return False
    return (55.3 <= lat <= 65.8 and lon >= 18.2) or (55.3 <= lat <= 59.0 and lon <= 12.1)

def apply_gdpr_blur(pil_img):
    """Detekterar och suddar ansikten (GDPR) automatiskt med OpenCV."""
    img_np = np.array(pil_img.convert("RGB"))
    gray = cv2.cvtColor(img_np, cv2.COLOR_RGB2GRAY)
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=(20, 20))
    for (x, y, w, h) in faces:
        roi = img_np[y:y+h, x:x+w]
        img_np[y:y+h, x:x+w] = cv2.GaussianBlur(roi, (51, 51), 30)
    return Image.fromarray(img_np), len(faces)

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
with tab1:
    st.warning("**Demoläge (Zero-Retention):** Råbilder behandlas enbart i RAM-minne och sparas aldrig på disk. Ladda upp testbilder här – för skarpa skyddsklassade uppdrag driftsätts AeroKlar i isolerad svensk servermiljö.")
    st.subheader("Automatisk bildsortering, horisontbeskärning & GDPR-anonymisering")
    c1, c2 = st.columns((2, 1))
    up = c1.file_uploader("Ladda upp drönarbilder (JPG/JPEG)", type=("jpg", "jpeg"), accept_multiple_files=True)
    enable_gdpr = c1.checkbox("Aktivera automatisk GDPR-suddning (blur) av ansikten på leveransklara bilder", value=True)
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
                blurred_count = 0

                if p is not None and p <= -75.0 and not sea:
                    stt = "GRÖN (Troligt undantag)"
                    out_bytes = raw
                    if enable_gdpr:
                        im = Image.open(io.BytesIO(raw))
                        im_blur, blurred_count = apply_gdpr_blur(im)
                        ib = io.BytesIO()
                        im_blur.save(ib, format="JPEG", quality=95)
                        out_bytes = ib.getvalue()
                    zf.writestr(f"1_GRON_Leveransklara/{fn}", out_bytes)
                elif p is not None and -75.0 < p <= -35.0 and not sea:
                    stt = "GUL (Auto-beskuren)"
                    im = Image.open(io.BytesIO(raw))
                    w, h = im.size
                    cr = im.crop((0, int(h * 0.35), w, h))
                    if enable_gdpr:
                        cr, blurred_count = apply_gdpr_blur(cr)
                    ib = io.BytesIO()
                    cr.save(ib, format="JPEG", quality=95)
                    zf.writestr(f"2_GUL_AutoBeskurna/BESKUREN_{fn}", ib.getvalue())
                    prevs.append((fn, im, cr))
                else:
                    stt = "RÖD (Sjöfartsverket)" if sea else "RÖD (Lantmäteriet)"
                    zf.writestr(f"3_ROD_Ansokan/{fn}", raw)
                res.append({"Filnamn": fn, "Status": stt, "Vinkel": p, "GDPR_Suddade": blurred_count, "lat": lat, "lon": lon, "Höjd": alt})
            df = pd.DataFrame(res)
            zf.writestr("ansokningsunderlag.csv", df.to_csv(index=False, sep=";").encode("utf-8"))
        st.success(f"Analyserade {len(files)} bilder!")
        colA, colB = st.columns((1.35, 1))
        colA.dataframe(df.loc[:, ("Filnamn", "Status", "Vinkel", "GDPR_Suddade", "Höjd")], use_container_width=True)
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
    st.subheader("SORA 2.5 Kartmotor (SCB 2025 + LFV Luftrum) & TSL7865-ansökan")
    if "drawn_geom" not in st.session_state:
        st.session_state.drawn_geom = {"type": "Point", "coordinates": (17.9445, 59.4032)}

    cl, cr = st.columns((1.15, 1))
    with cr:
        comp = st.text_input("Företagsnamn", "Nordic Drönarmätning AB")
        c_org, c_mgr = st.columns(2)
        org_nr = c_org.text_input("Org.nr", "559123-4567")
        manager = c_mgr.text_input("Verksamhetsansvarig", "Anna Andersson")
        c_em, c_ph = st.columns(2)
        email = c_em.text_input("E-post (delgivning)", "drift@nordicdronar.se")
        phone = c_ph.text_input("Telefon", "070-123 45 67")

        drone = st.text_input("Drönarmodell (Valfri tillverkare/modell)", "DJI Matrice 350 RTK / AIROLIT / Egenbyggd")
        size_options = (
            "< 1 meter (t.ex. Mavic 3, Skydio X10, mindre multikopter)",
            "1 – 3 meter (t.ex. Matrice 350, AIROLIT, mellanstor VTOL)",
            "> 3 meter (t.ex. Wingcopter 198, tunga lyftdrönare)"
        )
        drone_size = st.selectbox("Drönarens största dimension (SORA 2.5)", size_options)
        size_idx = size_options.index(drone_size)

        alt = st.slider("Max flyghöjd AGL (m)", 30, 120, 80)
        ctrl = st.checkbox("Inhägnat / kontrollerat industriområde (0 obehöriga på marken)")

    buffered_swe, buffered_wgs = build_buffered_zone(st.session_state.drawn_geom, alt)
    arc, airspace_msg = check_airspace_lfv(buffered_swe)

    with cl:
        st.markdown("**1. Rita flygkorridor (linje) eller flygområde (polygon) på kartan:**")
        m = folium.Map(location=(59.4032, 17.9445), zoom_start=11, attr="© OpenStreetMap")
        Draw(
            export=False,
            draw_options={"polyline": True, "polygon": True, "rectangle": True, "marker": True, "circle": False, "circlemarker": False},
            edit_options={"edit": False}
        ).add_to(m)

        folium.GeoJson(
            buffered_wgs,
            style_function=lambda x: {"fillColor": "#ff4b4b", "color": "#ff4b4b", "weight": 2, "fillOpacity": 0.25},
            tooltip=f"SORA 2.5 Ground Risk Buffer ({alt} m)"
        ).add_to(m)

        md = st_folium(m, height=430, width=620)
        if md and md.get("last_active_drawing"):
            new_geom = md.get("last_active_drawing").get("geometry")
            if new_geom and new_geom != st.session_state.drawn_geom:
                st.session_state.drawn_geom = new_geom
                st.rerun()

        geom_type = st.session_state.drawn_geom.get("type", "Point")
        st.caption(f"Aktiv geometri: **{geom_type}** | Röd zon = **{alt} m** Ground Risk Buffer (1:1)")

    with cr:
        if ctrl:
            pn, pl = 0, "Kontrollerat markområde (0 inv/km²)"
        else:
            with st.spinner("Analyserar SCB 2025-rutor längs hela rutten..."):
                pn, pl = get_scb_population_for_zone(buffered_swe)
                if pn is None:
                    pn, pl = 25, "Reservvärde (SCB WFS svarade ej)"

        igrc, sail, oso_list = calculate_sora25_full(pn, size_idx, arc)
        short_size = drone_size.split(" (")[0]

        if arc == "ARC-c":
            st.warning(f"**Luftrum (Automatisk LFV-koll):** {airspace_msg}")
        else:
            st.success(f"**Luftrum (Automatisk LFV-koll):** {airspace_msg}")

        st.info(
            f"**SCB 2025 Max Befolkning:** {pn} inv/km² ({pl})\n\n"
            f"**Ground Risk Buffer (1:1):** {alt} m runt {geom_type}\n\n"
            f"**SORA 2.5 Profil:** iGRC {igrc} | {arc} | **{sail}**"
        )

        centroid = buffered_swe.centroid
        from sora_engine import to_wgs84
        clon, clat = to_wgs84.transform(centroid.x, centroid.y)

        zip_app = generate_full_application_zip(
            comp, org_nr, manager, email, phone, drone, short_size,
            round(clat, 5), round(clon, 5), alt,
            pn, pl, airspace_msg, alt, igrc, arc, sail, oso_list
        )
        st.download_button(
            "Ladda ner Komplett Ansökningspaket (TSL7865 + Drifthandbok .zip)",
            zip_app,
            f"Transportstyrelsen_Ansokan_{comp.replace(' ', '_')}.zip",
            "application/zip",
            type="primary"
        )

    st.divider()
    st.subheader(f"Förhandsvisning: SORA 2.5 Operational Safety Objectives ({sail})")
    oso_df = pd.DataFrame(oso_list, columns=("OSO-ID", "Säkerhetsmål", "Kravnivå (Robustness)"))
    st.dataframe(oso_df, use_container_width=True, hide_index=True)

st.divider()
st.markdown("**Vill du uppgradera till SORA 2.5 eller köra skarpt pilotavtal (50 % rabatt)?** Kontakta **zakariya.osman12@outlook.com** för demo & uppstart.")
