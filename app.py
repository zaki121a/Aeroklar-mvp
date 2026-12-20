import streamlit as st
import pandas as pd
import zipfile
import io
import re
from PIL import Image

st.set_page_config(page_title="AeroKlar – Svensk Drönar-Compliance", layout="wide")
st.title("AeroKlar – Compliance-plattform för svenska drönaroperatörer")

tab1, tab2 = st.tabs(["1. Lantmäteri-tvätten (Bildsortering & Undantag)", "2. SORA 2.5 & Drifthandbok (Transportstyrelsen)"])

# --- FLIK 1: LANTMÄTERIET ---
with tab1:
    st.subheader("Automatisk sortering & beskärning enligt lagen (2016:319)")
    st.markdown("Ladda upp råbilder för att direkt sortera fram leveransklara undantagsbilder och skapa underlag till Lantmäteriet.")

    def extract_xmp(data, tag):
        match = re.search(rf'(?:drone-dji:)?{tag}="([^"]+)"'.encode(), data)
        return float(match.group(1)) if match else None

    uploaded_files = st.file_uploader("Dra och släpp drönarbilder (JPG/JPEG)", type=["jpg", "jpeg"], accept_multiple_files=True)

    if uploaded_files:
        results = []
        cropped_previews = []
        zip_buffer = io.BytesIO()
        
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            for file in uploaded_files:
                raw_bytes = file.read()
                pitch = extract_xmp(raw_bytes, "GimbalPitchDegree")
                lat = extract_xmp(raw_bytes, "GpsLatitude")
                lon = extract_xmp(raw_bytes, "GpsLongitude")
                alt = extract_xmp(raw_bytes, "RelativeAltitude")

                if pitch is not None and pitch <= -75.0:
                    status = "GRÖN (Troligt undantag)"
                    zf.writestr(f"1_GRON_Leveransklara/{file.name}", raw_bytes)
                elif pitch is not None and -75.0 < pitch <= -35.0:
                    status = "GUL (Auto-beskuren)"
                    img = Image.open(io.BytesIO(raw_bytes))
                    w, h = img.size
                    cropped = img.crop((0, int(h * 0.35), w, h))
                    img_byte_arr = io.BytesIO()
                    cropped.save(img_byte_arr, format='JPEG', quality=95)
                    zf.writestr(f"2_GUL_AutoBeskurna/BESKUREN_{file.name}", img_byte_arr.getvalue())
                    cropped_previews.append((file.name, img, cropped))
                else:
                    status = "RÖD (Kräver ansökan)"
                    zf.writestr(f"3_ROD_Lantmateriet_Ansokan/{file.name}", raw_bytes)

                results.append({
                    "Filnamn": file.name,
                    "Status": status,
                    "Kameravinkel (°)": pitch,
                    "lat": lat,
                    "lon": lon,
                    "Höjd (m)": alt
                })

            df = pd.DataFrame(results)
            csv_data = df.to_csv(index=False, sep=";").encode("utf-8")
            zf.writestr("ansokningsunderlag_lantmateriet.csv", csv_data)

        st.success(f"Analyserade {len(uploaded_files)} bilder!")
        
        col1, col2 = st.columns([1.2, 1])
        with col1:
            st.dataframe(df[["Filnamn", "Status", "Kameravinkel (°)", "Höjd (m)"]], use_container_width=True)
            st.download_button(
                label="Ladda ner färdigt ZIP-paket (Sorterade mappar + CSV)",
                data=zip_buffer.getvalue(),
                file_name="AeroKlar_Leveranspaket.zip",
                mime="application/zip",
                type="primary"
            )
        with col2:
            map_df = df.dropna(subset=["lat", "lon"])
            if not map_df.empty:
                st.map(map_df)

        if cropped_previews:
            st.divider()
            st.subheader("Förhandsvisning: Automatisk borttagning av horisont (Gula bilder)")
            for fname, orig_img, crop_img in cropped_previews[:3]:
                c1, c2 = st.columns(2)
                c1.image(orig_img, caption=f"Original: {fname}", use_container_width=True)
                c2.image(crop_img, caption=f"Auto-beskuren (horisont borttagen): {fname}", use_container_width=True)

# --- FLIK 2: SORA 2.5 & DRIFTHANDBOK ---
with tab2:
    st.subheader("SORA 2.5 Riskkalkylator & Svensk Drifthandbok")
    st.markdown("Beräkna markrisk (iGRC), luftrumsrisk (ARC) och generera ansökningsunderlag för Transportstyrelsen (TSL7865).")

    c_left, c_right = st.columns(2)
    with c_left:
        company_name = st.text_input("Företagsnamn", "Nordic Drönarmätning AB")
        drone_model = st.selectbox("Drönarmodell", ["DJI Matrice 350 RTK (Max 6,5 kg)", "DJI Dock 3 + Matrice 4TD (< 3 kg)", "DJI Mavic 3 Enterprise (< 1 kg)"])
        flight_alt = st.slider("Max flyghöjd AGL (meter)", 30, 120, 80)
        pop_density = st.selectbox("Befolkningstäthet i zonen (SCB-data)", [
            "Kontrollerat markområde (0 inv/km² – inhägnad täkt/industri)",
            "Glesbygd (< 5 inv/km²)",
            "Landsbygd / Småort (< 50 inv/km²)",
            "Förort / Tätort (< 500 inv/km²)"
        ])
        airspace = st.selectbox("Luftrum (LFV Drönarkartan)", [
            "Okontrollerat luftrum (G-luft) utanför flygplatszon",
            "Inom kontrollzon (CTR) – kräver samråd med ATS"
        ])

    with c_right:
        st.markdown("### Preliminärt SORA 2.5-resultat")
        grb = flight_alt  # 1:1 Ground Risk Buffer
        if "Kontrollerat" in pop_density:
            igrc = 1
            sail = "SAIL I (Lägsta risknivå)"
        elif "Glesbygd" in pop_density:
            igrc = 2
            sail = "SAIL II (Standard BVLOS)"
        elif "Landsbygd" in pop_density:
            igrc = 3
            sail = "SAIL II (Med M2 fallskärm/mitigering)"
        else:
            igrc = 5
            sail = "SAIL III / IV (Kräver utökad teknisk bevisföring)"

        arc = "ARC-b" if "Okontrollerat" in airspace else "ARC-c"
        st.info(f"**Ground Risk Buffer (1:1):** {grb} meter runt flygkorridor\n\n**Initial Ground Risk (iGRC):** {igrc}\n\n**Air Risk Class (ARC):** {arc}\n\n**Beräknad SAIL-nivå:** {sail}")

        om_text = f"""DRIFTHANDBOK (OPERATIONS MANUAL) – SORA 2.5
Operatör: {company_name}
Luftfartyg: {drone_model}
Max flyghöjd: {flight_alt} m AGL | Ground Risk Buffer: {grb} m
Befolkningsklassning (SCB): {pop_density}
Luftrumsklassning (LFV): {airspace}
Beräknad SORA 2.5-profil: iGRC {igrc} | {arc} | {sail}

1. ORGANISATION & ANSVAR
Verksamhetsansvarig (Accountable Manager) hos {company_name} ansvarar för att all verksamhet bedrivs enligt EU 2019/947 och Transportstyrelsens föreskrifter...
[Komplett 10-kapitelsmall genereras här för ansökan TSL7865]
"""
        st.download_button(
            label="Generera & Ladda ner Drifthandbok + SORA-underlag (.txt/.docx)",
            data=om_text.encode("utf-8"),
            file_name=f"SORA25_Drifthandbok_{company_name.replace(' ', '_')}.txt",
            mime="text/plain",
            type="primary"
        )
