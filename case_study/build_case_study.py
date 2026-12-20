"""Build the one-page case study PDF. Usage: python build_case_study.py"""
from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.lib.colors import HexColor, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Table, TableStyle, Image, Frame, KeepInFrame
from reportlab.pdfgen import canvas

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "case_study_policies.png"
OUT = HERE / "Tool_Change_Advisor_Case_Study.pdf"
DEMO_URL = ""  # add the GitHub Pages link once it is live

GREEN, INK, MUTE, MINT = HexColor("#1f7a55"), HexColor("#111111"), HexColor("#555555"), HexColor("#e3f5ec")
W, H = letter
M = 0.6 * 72

body = ParagraphStyle("b", fontName="Helvetica", fontSize=11, leading=14, textColor=INK, spaceAfter=4)
head = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=12.5, leading=15, textColor=GREEN, spaceBefore=7, spaceAfter=3)
bul = ParagraphStyle("li", parent=body, leftIndent=10, bulletIndent=0, spaceAfter=2)
small = ParagraphStyle("s", parent=body, fontSize=8, leading=10, textColor=MUTE)
kbig = ParagraphStyle("kb", fontName="Helvetica-Bold", fontSize=20, leading=23, textColor=GREEN)
klab = ParagraphStyle("kl", fontName="Helvetica", fontSize=9.5, leading=11.5, textColor=INK)

c = canvas.Canvas(str(OUT), pagesize=letter)
c.setTitle("Tool-Change Advisor: Case Study")
c.setAuthor("Wasima Raisha Hussain")

# header band
band = 1.05 * 72
c.setFillColor(GREEN); c.rect(0, H - band, W, band, stroke=0, fill=1)
c.setFillColor(white)
c.setFont("Helvetica-Bold", 20); c.drawString(M, H - 0.52 * 72, "Tool-Change Advisor for a CNC Milling Process")
c.setFont("Helvetica", 9.5)
c.drawString(M, H - 0.80 * 72, "Condition-based maintenance case study  |  Independent study by Wasima Raisha Hussain")

story = []
k = [[Paragraph("141 → 0", kbig), Paragraph("+15.8%", kbig), Paragraph("100%", kbig)],
     [Paragraph("tool-related failures in a replay of a 10,000-part machining log", klab),
      Paragraph("tools used vs. the recorded log (53.4 vs. 46.1 per 10k cutting min)", klab),
      Paragraph("agreement of the three deterministic failure rules with all 10,000 labels", klab)]]
kt = Table(k, colWidths=[(W - 2 * M) / 3] * 3)
kt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), MINT), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, 0), 8),
                        ("BOTTOMPADDING", (0, 1), (-1, 1), 8), ("LINEAFTER", (0, 0), (1, -1), 1, white)]))
story += [kt]

story += [Paragraph("The problem", head), Paragraph(
    "In the AI4I 2020 milling dataset (10,000 parts, synthetic), 141 of 339 failures were tool-related. Both kinds, "
    "tool wear and overstrain, depend on one decision: <b>when the cutting tool is changed</b>.", body)]

story += [Paragraph("The decision rule", head),
    Paragraph("Change the tool before a part that would carry wear past a <b>195-minute cap</b>, or", bul, bulletText="•"),
    Paragraph("when <b>wear × planned torque</b> reaches 90% of the part type's overstrain limit.", bul, bulletText="•"),
    Paragraph("Each trigger becomes a work order that an operator confirms. The log was replayed part by part "
              "(119 tool changes) under recorded practice, fixed intervals and the advisor.", body)]

story += [Paragraph("Result", head), Image(str(FIG), width=0.92 * (W - 2 * M), height=0.92 * (W - 2 * M) * 996 / 2605),
          Paragraph("Zero tool failures for 15.8% more tools. Fixed 195 min still allowed 18 failures. The longest fixed "
                    "interval with zero was 172 min, at 27.5% more tools, yet 170 min let 5 through.", body)]

story += [Paragraph("Verification and limits", head), Paragraph(
    "The three deterministic failure rules matched all 10,000 labels; results were cross-checked in SQL and Python, and three of "
    "my own errors were caught and fixed. Synthetic data, so this shows the method, not real savings.", body)]

story += [Paragraph("<b>Tools:</b> Python (pandas, NumPy, matplotlib), SQL, JavaScript, maintenance strategy, verification and validation.", body)]
foot = "Data: AI4I 2020 Predictive Maintenance Dataset, UCI Machine Learning Repository, DOI 10.24432/C5HS5C (CC BY 4.0)  |  linkedin.com/in/wrhussain"
if DEMO_URL:
    foot = f"Interactive demo and code: {DEMO_URL}  |  " + foot
story += [Paragraph(foot, small)]

top = H - band - 0.18 * 72
frame = Frame(M, 0.45 * 72, W - 2 * M, top - 0.45 * 72, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
kif = KeepInFrame(W - 2 * M, top - 0.45 * 72, story, mode="error")
frame.addFromList([kif], c)
c.save()
print("wrote", OUT)
