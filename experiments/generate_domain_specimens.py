"""Generate structured 8-page BIS tender analysis specimen PDFs for PPE & Solar domains.

Uses exact BIS standards metadata from standards_raw.json so all 6 canonical procurement
domains have both standards-corpus metadata AND multi-page tender specimen chunks.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_TENDERS_DIR = REPO_ROOT / "client" / "public" / "sample_tenders"
CHROME_BIN = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

SPECIMENS = [
    {
        "filename": "sample_ppe_safety_tender.pdf",
        "report_id": "IS-REP-00000007",
        "item": "Industrial Safety Helmets & Dielectric Footwear",
        "category": "Personal Protective Equipment",
        "readiness_score": 91,
        "pages": [
            {
                "title": "AI PROCUREMENT STANDARDS ANALYSIS REPORT",
                "subtitle": "Bureau of Indian Standards (BIS) Recommendation & Compliance Assessment",
                "body": """
                <p><strong>ID:</strong> IS-REP-00000007 &nbsp;|&nbsp; <strong>Date:</strong> 01 October 2026</p>
                <p><strong>PROCUREMENT ITEM:</strong> Industrial Safety Helmets &amp; Dielectric Footwear (1500 Sets)</p>
                <p><strong>CATEGORY:</strong> Personal Protective Equipment &nbsp;|&nbsp; <strong>STATUS:</strong> Verified &amp; Completed</p>
                <p><strong>PROCUREMENT SPECIFICATION READINESS SCORE:</strong> 91 / 100</p>
                <p>Standards Coverage: 95% | Testing QA Protocols: 90% | Safety &amp; Protection: 94% | Statutory Certification (QCO): 92% | Standard Edition Currency: 90%</p>
                <p>Supply and delivery of HDPE industrial safety helmets, 200J composite-toe dielectric safety shoes, and full body fall-arrest harnesses for transmission line and plant construction crews under DPIIT PPE Quality Control Orders.</p>
                """,
            },
            {
                "title": "SECTION 1: REQUIREMENT ANALYSIS & PARAMETER EXTRACTION",
                "subtitle": "REPORT ID: IS-REP-00000007",
                "body": """
                <p><strong>ORIGINAL PROCUREMENT REQUIREMENT EXCERPT:</strong> "Supply of heavy-duty hard hats with chin strap and dielectric insulation up to 2200V, antistatic slip-resistant steel-toe safety boots, and full body fall protection harnesses."</p>
                <table>
                  <tr><th>Engineering Parameter</th><th>Identified Specification Value</th><th>Confidence</th></tr>
                  <tr><td>Product Name</td><td>Industrial Safety Helmet, Safety Footwear &amp; Fall Harness</td><td>97% High</td></tr>
                  <tr><td>Procurement Category</td><td>Personal Protective Equipment (PPE)</td><td>96% High</td></tr>
                  <tr><td>Head Protection Material</td><td>Virgin HDPE / ABS shell with 6-point textile cradle &amp; chin strap</td><td>94% High</td></tr>
                  <tr><td>Dielectric Insulation</td><td>Tested up to 2200V AC per IS 2925 Amendment 2</td><td>95% High</td></tr>
                  <tr><td>Footwear Impact / Compression</td><td>200 Joules toecap impact, 15 kN compression, 1100N puncture sole</td><td>95% High</td></tr>
                  <tr><td>Fall Arrest Static Load</td><td>Minimum 15 kN webbing &amp; forged D-ring per IS 3521 (Part 1)</td><td>93% High</td></tr>
                </table>
                """,
            },
            {
                "title": "SECTION 2: RECOMMENDED INDIAN STANDARDS & RELEVANCE RANKING",
                "subtitle": "REPORT ID: IS-REP-00000007",
                "body": """
                <table>
                  <tr><th>Rank</th><th>Standard Number</th><th>Standard Title &amp; Scope</th><th>Role / Type</th><th>Relevance</th></tr>
                  <tr><td>1</td><td>IS 2925: 1984</td><td>Specification for Industrial Safety Helmets (2nd Revision, Reaffirmed 2021)</td><td>Primary Product</td><td>97%</td></tr>
                  <tr><td>2</td><td>IS 15298 (Part 2): 2016</td><td>Personal Protective Equipment - Part 2 Safety Footwear (Second Revision)</td><td>Primary Product</td><td>95%</td></tr>
                  <tr><td>3</td><td>IS 3521 (Part 1): 2021</td><td>Personal Protective Equipment Against Falls from a Height - Full Body Harness</td><td>Allied Product</td><td>90%</td></tr>
                  <tr><td>4</td><td>IS 15298 (Part 1): 2011</td><td>Test Methods for Safety Footwear (Impact 200J, Compression 15kN, Slip Resistance)</td><td>Testing Standard</td><td>89%</td></tr>
                  <tr><td>5</td><td>IS 8519: 1977</td><td>Guide for Selection of Industrial Safety Equipment</td><td>Safety Guide</td><td>82%</td></tr>
                </table>
                """,
            },
            {
                "title": "SECTION 3: STANDARDS RELATIONSHIP HIERARCHY & NORMATIVE MAP",
                "subtitle": "REPORT ID: IS-REP-00000007",
                "body": """
                <p><strong>PRIMARY HEAD &amp; FOOTWEAR PROTECTION:</strong> IS 2925: 1984 governs shock absorption, penetration resistance, flame retardance, and electrical insulation of industrial helmets; IS 15298 (Part 2): 2016 covers 200J toecap impact and glycerol/ceramic slip resistance.</p>
                <p><strong>NORMATIVE &amp; WORK-AT-HEIGHT REFERENCES:</strong> IS 9890: 1981 sets general requirements for non-metallic helmets while IS 3521 (Part 1): 2021 specifies dynamic drop and static strength requirements for full body harnesses and lanyards.</p>
                <p><strong>STATUTORY GUIDELINES:</strong> DGMS mines &amp; Factory Act safety codes require batch traceability and embossed BIS ISI license marking directly on shell brims and footwear outsoles.</p>
                """,
            },
            {
                "title": "SECTION 4: TENDER GAP ANALYSIS & RISK DIAGNOSTICS",
                "subtitle": "REPORT ID: IS-REP-00000007",
                "body": """
                <table>
                  <tr><th>Severity</th><th>Gap Category</th><th>Deficit Description</th><th>Actionable Tender Remedy</th></tr>
                  <tr><td>HIGH</td><td>Electrical Resistance Verification</td><td>Generic helmet clauses often omit Amendment No. 2 dielectric leak testing at 2200V AC.</td><td>Mandate IS 2925 Clauses 8.1-8.6 NABL type test reports including Amendment 2 insulation test.</td></tr>
                  <tr><td>MEDIUM</td><td>Slip Resistance Grade</td><td>Baseline tender did not specify SRC slip rating on ceramic tile and steel surfaces.</td><td>Require IS 15298 (Part 2): 2016 Amendment 1 slip resistance and 1100N sole puncture certification.</td></tr>
                </table>
                """,
            },
            {
                "title": "SECTION 5: STANDARD VERSION CURRENCY & CERTIFICATION MANDATES",
                "subtitle": "REPORT ID: IS-REP-00000007",
                "body": """
                <p><strong>STANDARD CURRENCY:</strong> IS 2925: 1984 (Reaffirmed 2021, supersedes IS 2925: 1975), IS 15298 (Part 2): 2016 (Reaffirmed 2022, supersedes 2011 edition), and IS 3521 (Part 1): 2021 are current active editions.</p>
                <table>
                  <tr><th>Certification Scheme</th><th>Statutory Mandate</th><th>Notifying Authority</th><th>Applicability</th></tr>
                  <tr><td>BIS ISI Mark (Scheme I)</td><td>Personal Protective Equipment QCO</td><td>DPIIT &amp; Ministry of Labour</td><td>MANDATORY</td></tr>
                  <tr><td>BIS ISI Mark (Scheme I)</td><td>Footwear made from Leather &amp; Other Materials QCO</td><td>DPIIT</td><td>MANDATORY</td></tr>
                </table>
                """,
            },
            {
                "title": "SECTION 6: ENFORCEABLE PROCUREMENT TECHNICAL SCHEDULE",
                "subtitle": "REPORT ID: IS-REP-00000007",
                "body": """
                <p><strong>Clause 1 — Scope of Supply:</strong> Manufacture, batch inspection, laboratory type testing, and supply of Industrial Safety Helmets, Safety Shoes, and Full Body Harnesses conforming strictly to active BIS standards and DPIIT Quality Control Orders.</p>
                <p><strong>Clause 2 — Mandatory Applicable Standards:</strong> All supplied equipment shall hold valid BIS ISI licenses (CM/L number) under IS 2925: 1984, IS 15298 (Part 2): 2016, and IS 3521 (Part 1): 2021.</p>
                <p><strong>Clause 3 — NABL Type Testing:</strong> Bidders shall furnish current NABL-accredited test reports covering shock attenuation, penetration, 2200V electrical resistance, 200J toecap impact, and dynamic fall arrest tests.</p>
                """,
            },
            {
                "title": "SECTION 7: PRE-PUBLICATION VERIFICATION CHECKLIST",
                "subtitle": "REPORT ID: IS-REP-00000007",
                "body": """
                <ul>
                  <li>Verify active BIS CM/L license validity on e-BIS Manakonline prior to PO award.</li>
                  <li>Verify DPIIT Footwear &amp; PPE Quality Control Order applicability.</li>
                  <li>Inspect batch marking of manufacture year, lot number, and ISI monogram on every unit.</li>
                </ul>
                """,
            },
        ],
    },
    {
        "filename": "sample_solar_pv_tender.pdf",
        "report_id": "IS-REP-00000008",
        "item": "540Wp Mono-PERC Crystalline Silicon Solar PV Modules",
        "category": "Solar & Renewable Energy",
        "readiness_score": 93,
        "pages": [
            {
                "title": "AI PROCUREMENT STANDARDS ANALYSIS REPORT",
                "subtitle": "Bureau of Indian Standards (BIS) Recommendation & Compliance Assessment",
                "body": """
                <p><strong>ID:</strong> IS-REP-00000008 &nbsp;|&nbsp; <strong>Date:</strong> 01 October 2026</p>
                <p><strong>PROCUREMENT ITEM:</strong> 540Wp Mono-PERC Crystalline Silicon Solar PV Modules (10 MWp)</p>
                <p><strong>CATEGORY:</strong> Solar &amp; Renewable Energy &nbsp;|&nbsp; <strong>STATUS:</strong> Verified &amp; Completed</p>
                <p><strong>PROCUREMENT SPECIFICATION READINESS SCORE:</strong> 93 / 100</p>
                <p>Standards Coverage: 97% | Testing QA Protocols: 92% | Safety &amp; Protection: 94% | Statutory Certification (CRS/ALMM): 95% | Standard Edition Currency: 92%</p>
                <p>Design qualification, type approval, safety certification, and utility grid supply of bifacial/monofacial 540Wp crystalline silicon terrestrial photovoltaic solar panels for rooftop and ground-mounted solar power plants.</p>
                """,
            },
            {
                "title": "SECTION 1: REQUIREMENT ANALYSIS & PARAMETER EXTRACTION",
                "subtitle": "REPORT ID: IS-REP-00000008",
                "body": """
                <p><strong>ORIGINAL PROCUREMENT REQUIREMENT EXCERPT:</strong> "Supply of MNRE ALMM enlisted 540W Mono-PERC solar PV modules rated 1500V DC with IP68 junction box, PID resistance, and 25-year linear power warranty."</p>
                <table>
                  <tr><th>Engineering Parameter</th><th>Identified Specification Value</th><th>Confidence</th></tr>
                  <tr><td>Product Name</td><td>540Wp Mono-PERC Crystalline Silicon Solar PV Module</td><td>98% High</td></tr>
                  <tr><td>Procurement Category</td><td>Solar &amp; Renewable Energy</td><td>97% High</td></tr>
                  <tr><td>System Voltage / Efficiency</td><td>1500V DC Max System Voltage, &ge; 20.8% Module Efficiency</td><td>95% High</td></tr>
                  <tr><td>Mechanical Wind / Snow Load</td><td>5400 Pa front static mechanical load per IS 14286 Clause 10.16</td><td>94% High</td></tr>
                  <tr><td>Junction Box &amp; Connectors</td><td>IP68 weatherproof split junction box with 3 bypass diodes</td><td>95% High</td></tr>
                  <tr><td>Regulatory Registration</td><td>BIS CRS Registration + MNRE ALMM enlistment mandatory</td><td>97% High</td></tr>
                </table>
                """,
            },
            {
                "title": "SECTION 2: RECOMMENDED INDIAN STANDARDS & RELEVANCE RANKING",
                "subtitle": "REPORT ID: IS-REP-00000008",
                "body": """
                <table>
                  <tr><th>Rank</th><th>Standard Number</th><th>Standard Title &amp; Scope</th><th>Role / Type</th><th>Relevance</th></tr>
                  <tr><td>1</td><td>IS 14286: 2010 / IEC 61215: 2005</td><td>Crystalline Silicon Terrestrial Photovoltaic (PV) Modules - Design Qualification &amp; Type Approval</td><td>Primary Product</td><td>98%</td></tr>
                  <tr><td>2</td><td>IS/IEC 61730 (Part 1 &amp; 2): 2004</td><td>Photovoltaic (PV) Module Safety Qualification - Construction &amp; Testing</td><td>Safety Standard</td><td>95%</td></tr>
                  <tr><td>3</td><td>IS 16221 (Part 2): 2015</td><td>Safety of Power Converters for Use in Photovoltaic Power Systems (Solar Inverters)</td><td>Related Equipment</td><td>84%</td></tr>
                  <tr><td>4</td><td>IS 3043: 2018</td><td>Code of Practice for Earthing (DC Array &amp; Structure Grounding)</td><td>Installation</td><td>81%</td></tr>
                </table>
                """,
            },
            {
                "title": "SECTION 3: STANDARDS RELATIONSHIP HIERARCHY & NORMATIVE MAP",
                "subtitle": "REPORT ID: IS-REP-00000008",
                "body": """
                <p><strong>DESIGN QUALIFICATION (IS 14286 / IEC 61215):</strong> Mandates environmental stress screening including thermal cycling (TC200), damp heat (85C / 85% RH for 1000 hours, Clause 10.13), humidity-freeze, hail impact, and 5400 Pa mechanical load testing.</p>
                <p><strong>ELECTRICAL &amp; FIRE SAFETY (IS/IEC 61730 Part 1 &amp; 2):</strong> Specifies Class II insulation clearance, wet leakage current, dielectric withstand test, cut susceptibility, and spread-of-flame fire classification for solar glass and backsheet assemblies.</p>
                <p><strong>PID AMENDMENT:</strong> Amendment No. 1 (2018) enforces Potential Induced Degradation testing under MNRE utility guidelines for high-voltage 1500V strings.</p>
                """,
            },
            {
                "title": "SECTION 4: TENDER GAP ANALYSIS & RISK DIAGNOSTICS",
                "subtitle": "REPORT ID: IS-REP-00000008",
                "body": """
                <table>
                  <tr><th>Severity</th><th>Gap Category</th><th>Deficit Description</th><th>Actionable Tender Remedy</th></tr>
                  <tr><td>HIGH</td><td>PID &amp; Damp Heat Compliance</td><td>Draft solar NIT lacked explicit PID (Potential Induced Degradation) and 1000-hr Damp Heat clauses.</td><td>Mandate IS 14286 Amendment 1 PID certificate and Clause 10.13 Damp Heat 85C/85% RH test reports.</td></tr>
                  <tr><td>HIGH</td><td>MNRE ALMM &amp; BIS CRS Check</td><td>Did not explicitly require active R-Number under BIS Compulsory Registration Order.</td><td>Enforce valid BIS CRS R-Number under MNRE Solar Photovoltaics Compulsory Registration Order.</td></tr>
                </table>
                """,
            },
            {
                "title": "SECTION 5: STANDARD VERSION CURRENCY & CERTIFICATION MANDATES",
                "subtitle": "REPORT ID: IS-REP-00000008",
                "body": """
                <p><strong>STANDARD CURRENCY:</strong> IS 14286: 2010 / IEC 61215: 2005 (with Amendment No. 1) and IS/IEC 61730 (Part 1 &amp; 2): 2004 are active mandatory compliance standards for crystalline silicon PV modules in India.</p>
                <table>
                  <tr><th>Certification Scheme</th><th>Statutory Mandate</th><th>Notifying Authority</th><th>Applicability</th></tr>
                  <tr><td>BIS CRS (R-Number) &amp; MNRE ALMM</td><td>Solar Photovoltaics Compulsory Registration Order</td><td>MNRE &amp; MeitY</td><td>MANDATORY</td></tr>
                </table>
                """,
            },
            {
                "title": "SECTION 6: ENFORCEABLE PROCUREMENT TECHNICAL SCHEDULE",
                "subtitle": "REPORT ID: IS-REP-00000008",
                "body": """
                <p><strong>Clause 1 — Scope of Supply:</strong> Engineering qualification, factory EL inspection, flash testing, and supply of 540Wp Mono-PERC Solar PV modules for grid-connected rooftop and utility solar plants.</p>
                <p><strong>Clause 2 — Mandatory Applicable Standards:</strong> Modules shall be certified to IS 14286: 2010 / IEC 61215 (including PID Amendment) and IS/IEC 61730 Part 1 &amp; 2 safety qualification, plus CEA Solar Safety Standards.</p>
                <p><strong>Clause 3 — RFID &amp; Flash Test Traceability:</strong> Each PV module must contain an embedded RF identification tag readable inside the laminate storing IV-curve flash parameters and BIS CRS R-number.</p>
                """,
            },
            {
                "title": "SECTION 7: PRE-PUBLICATION VERIFICATION CHECKLIST",
                "subtitle": "REPORT ID: IS-REP-00000008",
                "body": """
                <ul>
                  <li>Confirm bidder model is enlisted on active MNRE ALMM List-I and holds BIS CRS registration.</li>
                  <li>Validate NABL test reports for IS 14286 Damp Heat, Thermal Cycling, 5400 Pa load, and IS/IEC 61730 fire safety.</li>
                  <li>Verify IP68 rated junction boxes, UV-resistant solar DC cables, and Class II safety construction.</li>
                </ul>
                """,
            },
        ],
    },
]

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  @page { size: A4; margin: 18mm 16mm; }
  body { font-family: Arial, Helvetica, sans-serif; color: #111827; font-size: 10.5pt; line-height: 1.45; margin: 0; }
  .page { page-break-after: always; }
  .page:last-child { page-break-after: auto; }
  h1 { font-size: 14pt; color: #0f172a; border-bottom: 2px solid #1d4ed8; padding-bottom: 4px; margin: 0 0 4px 0; }
  .sub { font-size: 9pt; color: #475569; margin-bottom: 12px; font-weight: bold; }
  table { width: 100%; border-collapse: collapse; margin: 10px 0; font-size: 9.5pt; }
  th, td { border: 1px solid #cbd5e1; padding: 6px 8px; text-align: left; vertical-align: top; }
  th { background: #f1f5f9; font-weight: bold; }
</style>
</head>
<body>
__PAGES__
</body>
</html>
"""


def main() -> None:
    SAMPLE_TENDERS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dir = REPO_ROOT / "scratch"
    tmp_dir.mkdir(exist_ok=True)

    for spec in SPECIMENS:
        pages_html = []
        for idx, page in enumerate(spec["pages"], start=1):
            pages_html.append(
                f'<div class="page">'
                f'<h1>{page["title"]}</h1>'
                f'<div class="sub">{page["subtitle"]} — Page {idx} of {len(spec["pages"])}</div>'
                f'{page["body"]}'
                f"</div>"
            )
        html_path = tmp_dir / f"{spec['filename']}.html"
        html_path.write_text(
            HTML_TEMPLATE.replace("__PAGES__", "\n".join(pages_html)),
            encoding="utf-8",
        )
        out_pdf = SAMPLE_TENDERS_DIR / spec["filename"]
        subprocess.run(
            [
                CHROME_BIN,
                "--headless=new",
                "--disable-gpu",
                "--no-pdf-header-footer",
                f"--print-to-pdf={out_pdf}",
                f"file://{html_path}",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        print(f"Generated {out_pdf} ({out_pdf.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
