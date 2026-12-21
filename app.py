import streamlit as st
import pandas as pd
import numpy as np
import cv2
import zipfile, io, re, folium
from folium.plugins import Draw
from streamlit_folium import st_folium
from PIL import Image, ImageDraw, ExifTags
from sora_engine import build_buffered_zone, check_airspace_lfv, get_scb_population_for_zone, calculate_sora25_full, check_maritime_exact, evaluate_fast_track, to_wgs84
from doc_generator import generate_full_application_zip
from doc_generator import generate_full_application_zip, generate_self_audit_pdf


st.set_page_config(page_title="AeroKlar – Svensk Drönar-Compliance", layout="wide")

st.markdown("""
<style>
    @import url('https://googleapis.com');
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    #MainMenu, header, footer { visibility: hidden; }
    .block-container { padding-top: 1.5rem; padding-bottom: 3rem; max-width: 1240px; }
    .navbar { display: flex; justify-content: space-between; align-items: center; padding: 1rem 1.5rem; background: #0B192C; color: white; border-radius: 12px; margin-bottom: 1.5rem; box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
    .navbar-brand { font-size: 1.35rem; font-weight: 700; letter-spacing: -0.5px; }
    .navbar-badge { background: #1E3E62; color: #93C5FD; padding: 0.25rem 0.75rem; border-radius: 999px; font-size: 0.8rem; font-weight: 600; }
    .hero-box { background: linear-gradient(135deg, #0B192C 0%, #1E3E62 100%); color: white; padding: 3rem; border-radius: 16px; margin-bottom: 2rem; box-shadow: 0 10px 25px rgba(11,25,44,0.15); }
    .hero-box h1 { color: white; font-size: 2.4rem; font-weight: 700; margin-bottom: 0.75rem; letter-spacing: -0.5px; }
    .hero-box p { font-size: 1.1rem; color: #CBD5E1; max-width: 780px; line-height: 1.6; }
    .feature-card { background: #F8FAFC; padding: 1.5rem; border-radius: 12px; border: 1px solid #E2E8F0; border-top: 4px solid #0F4C81; height: 100%; }
    .feature-card h4 { margin-top: 0; color: #0B192C; font-weight: 600; }
    .metric-card { background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 10px; padding: 1rem; text-align: center; }
    .metric-label { font-size: 0.78rem; color: #64748B; text-transform: uppercase; font-weight: 600; letter-spacing: 0.5px; }
    .metric-value { font-size: 1.35rem; color: #0B192C; font-weight: 700; margin-top: 0.25rem; }
</style>
""", unsafe_allow_html=True)

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.markdown("""
    <div class="hero-box">
        <h1>AeroKlar – Slipp veckor av drönarbyråkrati</h1>
        <p>Sveriges första compliance-plattform för drönaroperatörer, mätkonsulter och byggbolag. 
        Generera färdiga SORA 2.5-underlag före start – och leverera undantagna bilder samma dag efter landning.</p>
    </div>
    """, unsafe_allow_html=True)

    c_info, c_login = st.columns((1.5, 1), gap="large")
    with c_info:
        st.subheader("Vad AeroKlar löser i er vardag")
        f1, f2 = st.columns(2)
        with f1:
            st.markdown("""
            <div class="feature-card">
                <h4>1. SORA 2.5 & TSL7865 på minuter</h4>
                <p>Rita er flygkorridor på kartan. Vi hämtar SCB 2025-befolkning och LFV-luftrum automatiskt och genererar komplett Drifthandbok + OSO 01–24.</p>
            </div>
            """, unsafe_allow_html=True)
        with f2:
            st.markdown("""
            <div class="feature-card">
                <h4>2. 10-sekunders Lantmäteri-tvätt</h4>
                <p>Sorterar automatiskt fram undantagna bilder, beskär horisonter, suddar ansikten (GDPR) och flaggar för kustzoner (Sjöfartsverket).</p>
            </div>
            """, unsafe_allow_html=True)

        st.write("")
        st.markdown("#### Exklusivt Pilotprogram 2027 (5 platser)")
        st.markdown(
            "Vi samarbetar just nu nära med **5 utvalda svenska drönarbolag, mäklarfotografer och mätkonsulter** "
            "för att finslipa arbetsflödet i skarp drift. Som pilotpartner får ni tidig åtkomst till hela plattformen "
            "och förmånliga pilotvillkor i utbyte mot er feedback."
        )


    with c_login:
        with st.container(border=True):
            st.subheader("Logga in i Pilotportalen")
            st.caption("Har ni fått en inbjudningskod? Ange den nedan för att testa skarpa V2-motorn.")
            pwd = st.text_input("Pilotkod", type="password", placeholder="Ange er pilotkod...")
            if st.button("Öppna plattformen", type="primary", use_container_width=True):
                valid_pwd = st.secrets.get("PILOT_PASSWORD", "AEROKLAR2027")
                if pwd == valid_pwd:
                    st.session_state.authenticated = True
                    st.rerun()
                else:
                    st.error("Ogiltig pilotkod.")
            st.divider()
            st.markdown("**Saknar ni pilotkod?**  \nBoka en 10-minuters demo eller begär pilotåtkomst av **Zakariya**.")

    st.divider()
    st.caption("AeroKlar | Säker svensk databehandling enligt Zero-Retention-principen & lagen (2016:319).")
    st.stop()
c_nav, c_out = st.columns((6, 1))
with c_nav:
    st.markdown("""
    <div class="navbar">
        <div>
            <span class="navbar-brand">AeroKlar</span>
            <span style="color:#94A3B8; margin-left:10px; font-size:0.9rem;">Svensk Drönar-Compliance & Luftrumsanalys</span>
        </div>
        <span class="navbar-badge">SORA 2.5 • SCB 2025 • Lagen (2016:319)</span>
    </div>
    """, unsafe_allow_html=True)
with c_out:
    st.write("")
    if st.button("Logga ut", use_container_width=True):
        st.session_state.authenticated = False
        st.rerun()

tab1, tab2 = st.tabs(("1. Lantmäteri-tvätten & Sjöfartsverket", "2. SORA 2.5 Kartmotor & TSL7865-paket"))

def extract_xmp(data, tag):
    m = re.search(rf'(?:drone-dji:)?{tag}="([^"]+)"'.encode(), data)
    return float(m.group(1)) if m else None
def get_gps_coords(raw_bytes):
    lat = extract_xmp(raw_bytes, "GpsLatitude")
    lon = extract_xmp(raw_bytes, "GpsLongitude")
    if lat is not None and lon is not None:
        return lat, lon
    try:
        img = Image.open(io.BytesIO(raw_bytes))
        exif = img._getexif()
        if exif:
            for tag, val in exif.items():
                if ExifTags.TAGS.get(tag) == "GPSInfo":
                    def to_deg(v):
                        return float(v[0]) + float(v[1]) / 60.0 + float(v[2]) / 3600.0
                    lat_val = to_deg(val[2])
                    if val[1] == "S":
                        lat_val = -lat_val
                    lon_val = to_deg(val[4])
                    if val[3] == "W":
                        lon_val = -lon_val
                    return lat_val, lon_val
    except Exception:
        pass
    return None, None


def apply_gdpr_blur(pil_img):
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
        ("DJI_001_Tak_Kista_Nadir.jpg", -90.0, 59.4032, 17.9445, 65.0, (46, 125, 50)),
        ("DJI_002_Vaxholm_Skargard_Kust.jpg", -88.0, 59.4025, 18.3650, 75.0, (25, 118, 210)),
        ("DJI_003_Fasad_Snedvinkel.jpg", -45.0, 59.4042, 17.9465, 55.0, (245, 166, 35)),
        ("DJI_004_Oversikt_Horisont.jpg", -12.0, 59.4050, 17.9480, 115.0, (211, 47, 47)),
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
    st.info("**Säkerhet & Zero-Retention:** Uppladdade filer behandlas uteslutande i RAM-minnet och raderas omedelbart efter nedladdning.")
    with st.container(border=True):
        st.subheader("Automatisk bildsortering, kustlinjekontroll (Sjöfartsverket) & GDPR-blur")
        c1, c2 = st.columns((2, 1))
        up = c1.file_uploader("Ladda upp drönarbilder (DJI, Autel, Skydio, Parrot – JPG)", type=("jpg", "jpeg"), accept_multiple_files=True)
        col_chk1, col_chk2 = c1.columns(2)
        enable_gdpr = col_chk1.checkbox("GDPR-suddning (blur) av ansikten", value=True)
        strip_meta = col_chk2.checkbox("Rensa GPS/EXIF från färdiga bilder", value=True)
        c2.write("")
        c2.write("")
        demo = c2.button("Testa med 4 exempelbilder (inkl. skärgårdsbild)", use_container_width=True)

    files = list((f.name, f.read()) for f in up) if up else (create_demos() if demo else list())
    if files:
        res, prevs, zbuf = list(), list(), io.BytesIO()
        with st.spinner("Kontrollerar kameravinklar, kustlinje, GDPR och skapar egenkontrollintyg..."):
            with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
                for fn, raw in files:
                    p = extract_camera_pitch(raw)
                    lat, lon = get_gps_coords(raw)

                    alt = extract_xmp(raw, "RelativeAltitude")
                    is_sea, sea_msg = check_maritime_exact(lat, lon)
                    blurred_count = 0

                    if p is not None and p <= -75.0 and not is_sea:
                        stt = "GRÖN (Troligt undantag – Lantmäteriet)"
                        im = Image.open(io.BytesIO(raw))
                        if enable_gdpr:
                            im, blurred_count = apply_gdpr_blur(im)
                        if strip_meta:
                            out_bytes = strip_exif_data(im)
                        else:
                            ib = io.BytesIO()
                            im.save(ib, format="JPEG", quality=95)
                            out_bytes = ib.getvalue()
                        zf.writestr(f"1_GRON_Leveransklara/{fn}", out_bytes)

                    elif p is not None and -75.0 < p <= -35.0 and not is_sea:
                        stt = "GUL (Auto-beskuren – Kontrollera)"
                        im_orig = Image.open(io.BytesIO(raw))
                        w, h = im_orig.size
                        cr = im_orig.crop((0, int(h * 0.35), w, h))
                        if enable_gdpr:
                            cr, blurred_count = apply_gdpr_blur(cr)
                        if strip_meta:
                            out_bytes = strip_exif_data(cr)
                        else:
                            ib = io.BytesIO()
                            cr.save(ib, format="JPEG", quality=95)
                            out_bytes = ib.getvalue()
                        zf.writestr(f"2_GUL_AutoBeskurna/BESKUREN_{fn}", out_bytes)
                        prevs.append((fn, im_orig, cr))

                    else:
                        stt = f"RÖD ({sea_msg})" if is_sea else "RÖD (Horisont/Vinkel – Lantmäteriet)"
                        zf.writestr(f"3_ROD_Ansokan/{fn}", raw)

                    res.append({
                        "Filnamn": fn,
                        "Status": stt,
                        "Vinkel": p,
                        "GDPR_Suddade": blurred_count,
                        "lat": lat,
                        "lon": lon,
                        "Höjd": alt
                    })

                df = pd.DataFrame(res)
                zf.writestr("ansokningsunderlag.csv", df.to_csv(index=False, sep=";").encode("utf-8"))
                pdf_cert = generate_self_audit_pdf(res)
                zf.writestr("Intyg_Egenkontroll_2016_319.pdf", pdf_cert)

        st.success(f"Analyserade {len(files)} bilder och skapade PDF-intyg på egenkontroll!")
        green_yellow_cnt = sum(1 for r in res if "GRÖN" in r["Status"] or "GUL" in r["Status"])
        red_cnt = len(res) - green_yellow_cnt
        st.info(
            f"**Resultat för Lantmäteriet:** **{green_yellow_cnt} av {len(res)} bilder** klarar undantagsreglerna och kan levereras till kund **idag (0 dagars väntan)**. "
            f"Endast **{red_cnt} bilder** behöver skickas in för granskning (paketerade i mapp 3)."
        )

        colA, colB = st.columns((1.4, 1))
        colA.dataframe(df.loc[:, ("Filnamn", "Status", "Vinkel", "GDPR_Suddade")], use_container_width=True)
        colA.download_button(
            "Ladda ner ZIP-paket (Sorterade bilder + PDF-intyg + CSV)",
            zbuf.getvalue(),
            "AeroKlar_Leveranspaket.zip",
            "application/zip",
            type="primary"
        )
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
    if "drawn_geom" not in st.session_state:
        st.session_state.drawn_geom = {"type": "Point", "coordinates": (17.9445, 59.4032)}

    cl, cr = st.columns((1.15, 1), gap="medium")
    with cr:
        with st.container(border=True):
            st.markdown("#### 2. Operatörs- & drönardata")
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
        with st.container(border=True):
            st.markdown("#### 1. Rita flygkorridor eller område på kartan")
            m = folium.Map(location=(59.4032, 17.9445), zoom_start=11, attribution_control=False)
            Draw(
                export=False,
                draw_options={"polyline": True, "polygon": True, "rectangle": True, "marker": True, "circle": False, "circlemarker": False},
                edit_options={"edit": False}
            ).add_to(m)

            folium.GeoJson(
                buffered_wgs,
                style_function=lambda x: {"fillColor": "#0F4C81", "color": "#0F4C81", "weight": 2, "fillOpacity": 0.25},
                tooltip=f"SORA 2.5 Ground Risk Buffer ({alt} m)"
            ).add_to(m)

            md = st_folium(m, height=420, use_container_width=True)
            if md and md.get("last_active_drawing"):
                new_geom = md.get("last_active_drawing").get("geometry")
                if new_geom and new_geom != st.session_state.drawn_geom:
                    st.session_state.drawn_geom = new_geom
                    st.rerun()

            geom_type = st.session_state.drawn_geom.get("type", "Point")
            st.caption(f"Aktiv geometri: **{geom_type}** | Blå zon = **{alt} m** Ground Risk Buffer (1:1)")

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

        ft_title, ft_desc, ft_tip = evaluate_fast_track(buffered_swe, pn, size_idx, arc, alt, ctrl)
        if "0 dagars" in ft_title:
            st.success(f"**Rekommenderat spår: {ft_title}**\n\n{ft_desc}")
        elif "Snabbspår" in ft_title:
            st.info(f"**Rekommenderat spår: {ft_title}**\n\n{ft_desc}")
        else:
            st.warning(f"**Rekommenderat spår: {ft_title}**\n\n{ft_desc}")
        if ft_tip:
            st.caption(f"**Optimeringstips för snabbare godkännande:** {ft_tip}")

        if arc == "ARC-c":
            st.warning(f"**Luftrum (LFV-koll):** {airspace_msg}")
        else:
            st.success(f"**Luftrum (LFV-koll):** {airspace_msg}")

        k1, k2, k3 = st.columns(3)
        k1.markdown(f'<div class="metric-card"><div class="metric-label">SCB 2025</div><div class="metric-value">{pn} inv/km²</div></div>', unsafe_allow_html=True)
        k2.markdown(f'<div class="metric-card"><div class="metric-label">Luftrum</div><div class="metric-value">{arc}</div></div>', unsafe_allow_html=True)
        k3.markdown(f'<div class="metric-card"><div class="metric-label">Riskklass</div><div class="metric-value">{sail}</div></div>', unsafe_allow_html=True)
        st.write("")

        centroid = buffered_swe.centroid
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
            type="primary",
            use_container_width=True
        )

    st.divider()
    st.subheader(f"Förhandsvisning: SORA 2.5 Operational Safety Objectives ({sail})")
    oso_df = pd.DataFrame(oso_list, columns=("OSO-ID", "Säkerhetsmål", "Kravnivå (Robustness)"))
    st.dataframe(oso_df, use_container_width=True, hide_index=True)

st.divider()
st.caption(
    "**Juridisk ansvarsfriskrivning:** AeroKlar tillhandahåller tekniskt beslutsstöd, automatiserad geodataanalys och dokumentgenerering. "
    "En grönmarkering eller auto-beskärning utgör ingen myndighetsgaranti – den enskilde UAS-operatören bär alltid det formella juridiska ansvaret "
    "för att säkerställa att inga skyddsobjekt syns i materialet enligt lagen (2016:319) samt att flygning sker i enlighet med EU-förordning 2019/947 och Transportstyrelsens villkor."
)
