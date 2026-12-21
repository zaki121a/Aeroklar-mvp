import io
import zipfile
from datetime import date
from docx import Document
from fpdf import FPDF

def generate_full_application_zip(comp, org_nr, manager, email, phone, drone, size_label, lat, lon, alt, pop_n, pop_l, air, grb, igrc, arc, sail, oso_list):
    today_str = date.today().isoformat()

    # 1. SKAPA DRIFTHANDBOKEN (OPERATIONS MANUAL)
    doc_om = Document()
    doc_om.add_heading("DRIFTHANDBOK (OPERATIONS MANUAL) – SORA 2.5", 0)
    doc_om.add_paragraph(
        f"Utgåva 1.0 | Datum: {today_str} | Genererad via AeroKlar Compliance Platform\n"
        f"Bilaga till ansökan om operativ auktorisation enligt EU 2019/947 & Transportstyrelsen"
    )

    doc_om.add_heading("0. Dokumentkontroll och Operatörssammanfattning", level=1)
    t = doc_om.add_table(rows=8, cols=2)
    t.style = "Table Grid"
    meta_rows = (
        ("Operatör / Företagsnamn", f"{comp} (Org.nr: {org_nr})"),
        ("Verksamhetsansvarig (Accountable Manager)", f"{manager} ({email}, {phone})"),
        ("Luftfartyg (UAS) & SORA-storleksklass", f"{drone} | {size_label}"),
        ("Primära verksamhetskoordinater (WGS84)", f"{lat}, {lon}"),
        ("Max flyghöjd / Ground Risk Buffer (1:1)", f"{alt} m AGL / {grb} m buffert"),
        ("Befolkningstäthet i zonen (SCB 2025)", f"{pop_n} inv/km² ({pop_l})"),
        ("Luftrumsklassificering (LFV)", air),
        ("Beräknad SORA 2.5 Riskprofil", f"iGRC {igrc} | {arc} | {sail}")
    )
    for i, (k, v) in enumerate(meta_rows):
        t.cell(i, 0).text = k
        t.cell(i, 1).text = v

    chapters = (
        ("1. Organisation och ansvarsfördelning", f"Verksamhetsansvarig ({manager}) hos {comp} ansvarar för resurser och regelefterlevnad enligt EU 2019/947."),
        ("2. Kompetens, utbildning och medicinska krav", "Fjärrpiloter innehar giltigt drönarkort (A1/A3, A2/STS) och genomgår praktisk repetitionsutbildning var 6:e månad."),
        ("3. Tekniska specifikationer (UAS-systemet)", f"Operationen genomförs med {drone} ({size_label}) med aktiv geofencing, höjdspärr och Return-to-Home (RTH)."),
        ("4. Underhåll och luftvärdighet", "Förebyggande underhåll av propellrar, batterier och firmware dokumenteras i underhållslogg."),
        ("5. Operativa begränsningar, SORA 2.5 och luftrum", f"Max höjd {alt} m AGL, Ground Risk Buffer {grb} m. Luftrum: {air}. Kontroll mot LFV drönarkarta och NOTAM före varje start."),
        ("6. Normala procedurer (SOP)", "Platsbesiktning, väderkontroll, genomgång med teamet samt kontroll mot lagen (2016:319) avseende spridningstillstånd."),
        ("7. Onormala och kritiska procedurer", "Vid Lost Link aktiveras RTH. Vid intrång av bemannat flyg påbörjas omedelbar nedstigning."),
        ("8. Nödberedskapsplan (ERP)", "Vid haveri larmas 112 och lokal flygtrafikledning (ATS) omedelbart."),
        ("9. Rapportering av händelser och tillbud", "Allvarliga tillbud rapporteras till Transportstyrelsen inom 72 timmar enligt EU-förordning 376/2014.")
    )
    for title, body in chapters:
        doc_om.add_heading(title, level=1)
        doc_om.add_paragraph(body)

    doc_om.add_heading("10. Bilaga A: SORA 2.5 Operational Safety Objectives (OSO #01–#24)", level=1)
    oso_table = doc_om.add_table(rows=len(oso_list) + 1, cols=3)
    oso_table.style = "Table Grid"
    oso_table.cell(0, 0).text = "OSO-ID"
    oso_table.cell(0, 1).text = "Säkerhetsmål (Operational Safety Objective)"
    oso_table.cell(0, 2).text = "Kravnivå (Robustness)"
    for idx, (oid, desc, lvl) in enumerate(oso_list, start=1):
        oso_table.cell(idx, 0).text = oid
        oso_table.cell(idx, 1).text = desc
        oso_table.cell(idx, 2).text = lvl

    om_io = io.BytesIO()
    doc_om.save(om_io)

    # 2. SKAPA ANSÖKNINGSUNDERLAG TSL7865 / EASA FORM 208
    doc_form = Document()
    doc_form.add_heading("ANSÖKAN OM OPERATIV AUKTORISATION – TSL7865 / EASA FORM 208", 0)
    doc_form.add_paragraph(f"Inlämnas till: Transportstyrelsen, Sjö- och luftfartsavdelningen | Datum: {today_str}")

    doc_form.add_heading("Avsnitt 1: Uppgifter om UAS-operatören", level=1)
    tf1 = doc_form.add_table(rows=5, cols=2)
    tf1.style = "Table Grid"
    f1_rows = (
        ("1.1 Operatörens namn / Juridisk person", comp),
        ("1.2 Organisationsnummer", org_nr),
        ("1.3 Verksamhetsansvarig (Accountable Manager)", manager),
        ("1.4 E-postadress för delgivning", email),
        ("1.5 Telefonnummer", phone),
    )
    for i, (k, v) in enumerate(f1_rows):
        tf1.cell(i, 0).text = k
        tf1.cell(i, 1).text = v

    doc_form.add_heading("Avsnitt 2: Uppgifter om UAS & Operationell riskbedömning (SORA 2.5)", level=1)
    tf2 = doc_form.add_table(rows=7, cols=2)
    tf2.style = "Table Grid"
    f2_rows = (
        ("2.1 Typ av ansökan", "Ny operativ auktorisation enligt Artikel 12 i (EU) 2019/947 (SORA 2.5)"),
        ("2.2 Tillverkare och modell av UAS", f"{drone} ({size_label})"),
        ("2.3 Geografisk placering (Centrumkoordinat WGS84)", f"{lat}, {lon}"),
        ("2.4 Maximal flyghöjd & Ground Risk Buffer", f"{alt} m AGL / {grb} m buffert"),
        ("2.5 Befolkningstäthet & Initial Markrisk (iGRC)", f"{pop_n} inv/km² (SCB 2025) -> iGRC {igrc}"),
        ("2.6 Luftrumsrisk (ARC) & Slutlig SAIL-nivå", f"{arc} -> {sail}"),
        ("2.7 Bifogad Drifthandbok (Operations Manual)", f"Ja – Drifthandbok_SORA25_{comp}.docx (Utgåva 1.0)")
    )
    for i, (k, v) in enumerate(f2_rows):
        tf2.cell(i, 0).text = k
        tf2.cell(i, 1).text = v

    doc_form.add_heading("Avsnitt 3: Operatörens försäkran och underskrift", level=1)
    doc_form.add_paragraph(
        f"Jag försäkrar härmed på heder och samvete att verksamheten hos {comp} kommer att bedrivas i enlighet med "
        "förordning (EU) 2019/947, bilagda Drifthandbok samt de villkor som Transportstyrelsen fastställer i den operativa auktorisationen.\n\n"
        f"Ort och datum: ________________________, {today_str}\n\n"
        f"Underskrift verksamhetsansvarig: ____________________________________ ({manager})"
    )

    form_io = io.BytesIO()
    doc_form.save(form_io)

    # PAKETERA BÅDA DOKUMENTEN I EN FÄRDIG ZIP-FIL
    zip_out = io.BytesIO()
    with zipfile.ZipFile(zip_out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"1_Ansokan_TSL7865_{comp.replace(' ', '_')}.docx", form_io.getvalue())
        zf.writestr(f"2_Drifthandbok_SORA25_{comp.replace(' ', '_')}.docx", om_io.getvalue())
    return zip_out.getvalue() 


def clean_latin1(text):
    return (
        str(text)
        .replace("Å", "A").replace("å", "a")
        .replace("Ä", "A").replace("ä", "a")
        .replace("Ö", "O").replace("ö", "o")
        .encode("latin-1", "replace").decode("latin-1")
    )

def generate_self_audit_pdf(results_list, operator_name="Registrerad UAS-operator"):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 10, "INTYG OM UTFORD EGENKONTROLL - LAGEN (2016:319)", ln=True)
    
    pdf.set_font("Helvetica", "", 10)
    safe_op = clean_latin1(operator_name)
    pdf.cell(0, 8, f"Datum: {date.today().isoformat()} | System: AeroKlar Compliance | Operator: {safe_op}", ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", "", 9)
    pdf.multi_cell(0, 5, (
        "Detta dokument utgor teknisk dokumentation over utford egenkontroll av flygbilder avseende "
        "undantagsreglerna i lagen (2016:319) om skydd for geografisk information samt Lantmateriets foreskrifter (LMFS 2016:1). "
        "Bilder markerade som GRON eller GUL har verifierats avseende kameravinkel (nadir/beskuren horisont) samt kontrollerats "
        "mot svenskt sjoterritorium (Sjofartsverket). Den enskilde operatoren ansvarar alltid for att inga skyddsobjekt syns i bild."
    ))
    pdf.ln(6)

    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(65, 8, "Filnamn", border=1)
    pdf.cell(65, 8, "Bedomning / Status", border=1)
    pdf.cell(25, 8, "Vinkel", border=1)
    pdf.cell(35, 8, "GPS (Lat, Lon)", border=1, ln=True)

    pdf.set_font("Helvetica", "", 8)
    for row in results_list:
        fn = clean_latin1(row.get("Filnamn", ""))[:32]
        stt = clean_latin1(row.get("Status", ""))[:34]
        vinkel = f"{row.get('Vinkel')} deg" if row.get("Vinkel") is not None else "Saknas"
        lat = row.get("lat")
        lon = row.get("lon")
        gps_str = f"{round(lat, 4)}, {round(lon, 4)}" if (lat and lon) else "Saknas"

        pdf.cell(65, 7, fn, border=1)
        pdf.cell(65, 7, stt, border=1)
        pdf.cell(25, 7, vinkel, border=1)
        pdf.cell(35, 7, gps_str, border=1, ln=True)

    return bytes(pdf.output())


