import io
from datetime import date
from docx import Document

def generate_full_operations_manual(comp, org_nr, manager, drone, size_label, lat, lon, alt, pop_n, pop_l, air, grb, igrc, arc, sail, oso_list):
    doc = Document()
    today_str = date.today().isoformat()

    doc.add_heading("DRIFTHANDBOK (OPERATIONS MANUAL) – SORA 2.5", 0)
    doc.add_paragraph(
        f"Utgåva 1.0 | Datum: {today_str} | Genererad via AeroKlar Compliance Platform\n"
        f"Underlag för ansökan om operativ auktorisation enligt EU 2019/947 & Transportstyrelsen (TSL7865 / EASA Form 208)"
    )

    doc.add_heading("0. Dokumentkontroll och Operatörssammanfattning", level=1)
    t = doc.add_table(rows=8, cols=2)
    t.style = "Table Grid"
    meta_rows = (
        ("Operatör / Företagsnamn", f"{comp} (Org.nr: {org_nr})"),
        ("Verksamhetsansvarig (Accountable Manager)", manager),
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
        ("1. Organisation och ansvarsfördelning",
         f"1.1 Verksamhetsansvarig (Accountable Manager): {manager} hos {comp} har det övergripande ansvaret för att verksamheten har tillräckliga resurser och bedrivs i enlighet med EU-förordning 2019/947 samt Transportstyrelsens föreskrifter.\n"
         "1.2 Flygchef / Säkerhetsansvarig: Ansvarar för att denna Drifthandbok hålls uppdaterad, att riskanalyser följs och att avvikelser rapporteras.\n"
         "1.3 Fjärrpilot (Remote Pilot): Bär det direkta operativa ansvaret för säkerheten före, under och efter varje flygning."),

        ("2. Kompetens, utbildning och medicinska krav",
         "2.1 Behörighetskrav: Samtliga fjärrpiloter ska inneha giltigt drönarkort (A1/A3 samt A2/STS) och genomgått operatörsspecifik utbildning anpassad för aktuell SAIL-nivå.\n"
         "2.2 Repetitionsutbildning: Praktisk träning i nödprocedurer (bortfall av C2-länk, GPS-fel, intrång av luftfartyg) genomförs minst var sjätte månad och dokumenteras.\n"
         "2.3 Medicinsk lämplighet: Fjärrpilot får inte tjänstgöra under påverkan av alkohol, droger eller trötthet (minst 8 timmars vila före tjänstgöring)."),

        ("3. Tekniska specifikationer (UAS-systemet)",
         f"3.1 Luftfartyg: Operationen genomförs med {drone} inom storleksklass {size_label}.\n"
         "3.2 Markkontrollstation (GCS) & C2-länk: Styr- och telemetrilänk övervakas kontinuerligt. Automatisk Return-to-Home (RTH) och geofencing aktiveras före start.\n"
         "3.3 Begränsningssystem (Containment): Flygvolym och maxhöjd programmeras i drönarens styrsystem för att hindra att drönaren lämnar godkänd operationell volym."),

        ("4. Underhåll och luftvärdighet",
         "4.1 Förebyggande underhåll: Kontroll av propellrar, motorer, sensorer och batterihälsa utförs enligt tillverkarens intervall.\n"
         "4.2 Underhållslogg: Samtliga serviceåtgärder, firmware-uppdateringar och komponentbyten loggas digitalt per individnummer."),

        ("5. Operativa begränsningar, SORA 2.5 och luftrum",
         f"5.1 Geografisk volym & Ground Risk Buffer: Max flyghöjd är {alt} m AGL med en beräknad Ground Risk Buffer på {grb} m runt flygkorridoren enligt SORA 2.5.\n"
         f"5.2 Luftrum & samordning: {air}. Kontroll mot LFV:s drönarkarta, restriktionsområden och aktuella NOTAM är obligatorisk före varje start.\n"
         "5.3 Väderminima: Flygning får endast ske inom tillverkarens vindgränser, god sikt och utan risk för nedisning."),

        ("6. Normala procedurer (SOP – Standard Operating Procedures)",
         "6.1 Före flygning (Pre-flight): Platsbesiktning på marken, kontroll av avspärrningar/markrisk, verifiering av batterier, C2-länk, RTH-höjd samt kontroll mot lagen (2016:319) avseende spridningstillstånd.\n"
         "6.2 Under flygning (In-flight): Kontinuerlig övervakning av telemetri, batterinivå, höjd och omgivande luftrum.\n"
         "6.3 Efter flygning (Post-flight): Visuell besiktning av luftfartyg, loggning av flygtid och säker hantering av insamlad sensordata."),

        ("7. Onormala och kritiska procedurer (Contingency & Emergency)",
         "7.1 Bortfall av C2-länk (Lost Link): Drönaren initierar automatiskt förprogrammerad RTH på säker höjd eller landar på fördefinierad nödlandningsplats.\n"
         "7.2 GPS-bortfall eller sensorfel: Fjärrpiloten växlar omedelbart till manuellt/stabiliserat läge (ATTI) och genomför kontrollerad nedstigning.\n"
         "7.3 Intrång av bemannat luftfartyg: Omedelbar nedstigning till låg höjd eller nödlandning för att lämna företräde åt all bemannad luftfart.\n"
         "7.4 Fly-away: Om drönaren lämnar godkänd volym aktiveras nödstopp/FTS och lokal flygtrafikledning (ATS) kontaktas omedelbart."),

        ("8. Nödberedskapsplan (ERP – Emergency Response Plan)",
         "8.1 Vid haveri eller personskada: Larma 112 omedelbart, spärra av olycksplatsen, hantera eventuell litiumbatteribrand och säkra drönaren.\n"
         "8.2 Kontaktvägar: Lokal flygtrafikledning (ATS), Transportstyrelsens tjänsteman i beredskap samt verksamhetsansvarig kontaktas enligt beredskapslista."),

        ("9. Rapportering av händelser och tillbud",
         "9.1 Lagstadgad rapportering: Allvarliga tillbud och haverier ska rapporteras till Transportstyrelsen inom 72 timmar i enlighet med EU-förordning 376/2014.\n"
         "9.2 Intern uppföljning: Samtliga avvikelser analyseras internt för att uppdatera riskanalys och rutiner.")
    )

    for title, body in chapters:
        doc.add_heading(title, level=1)
        doc.add_paragraph(body)

    doc.add_heading("10. Bilaga A: SORA 2.5 Operational Safety Objectives (OSO #01–#24)", level=1)
    doc.add_paragraph(f"Nedanstående säkerhetsmål och robusthetsnivåer gäller för beräknad risknivå ({sail}):")

    oso_table = doc.add_table(rows=len(oso_list) + 1, cols=3)
    oso_table.style = "Table Grid"
    oso_table.cell(0, 0).text = "OSO-ID"
    oso_table.cell(0, 1).text = "Säkerhetsmål (Operational Safety Objective)"
    oso_table.cell(0, 2).text = "Kravnivå (Robustness)"

    for idx, (oid, desc, lvl) in enumerate(oso_list, start=1):
        oso_table.cell(idx, 0).text = oid
        oso_table.cell(idx, 1).text = desc
        oso_table.cell(idx, 2).text = lvl

    bio = io.BytesIO()
    doc.save(bio)
    return bio.getvalue()
