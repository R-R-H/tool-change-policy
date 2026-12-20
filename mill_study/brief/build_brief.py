"""Build the two-page technical brief for the mill study. Usage: python build_brief.py"""
from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.lib.colors import HexColor, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, Table,
                                TableStyle, Image, KeepTogether)

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
OUT = HERE / "Tool_Replacement_Study_Brief.pdf"
W, H = letter
M = 0.6 * 72
GREEN, INK, MUTE, MINT, LINE = (HexColor("#1f5e47"), HexColor("#111111"), HexColor("#555555"),
                                HexColor("#e6f2ec"), HexColor("#c9d6cf"))

body = ParagraphStyle("b", fontName="Helvetica", fontSize=11, leading=14.2, textColor=INK, spaceAfter=5)
bul = ParagraphStyle("li", parent=body, leftIndent=12, bulletIndent=2, spaceAfter=3)
h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=GREEN, spaceBefore=6, spaceAfter=3)
head = ParagraphStyle("hd", fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=INK, spaceAfter=6)
cap = ParagraphStyle("cap", fontName="Helvetica-Oblique", fontSize=9.5, leading=12, textColor=MUTE, spaceBefore=2, spaceAfter=8)
kbig = ParagraphStyle("kb", fontName="Helvetica-Bold", fontSize=21, leading=24, textColor=GREEN)
klab = ParagraphStyle("kl", fontName="Helvetica", fontSize=9.5, leading=12, textColor=INK)
cell = ParagraphStyle("c", fontName="Helvetica", fontSize=10, leading=12.5, textColor=INK)
cellb = ParagraphStyle("cb", parent=cell, fontName="Helvetica-Bold")
small = ParagraphStyle("s", fontName="Helvetica", fontSize=8.5, leading=10.5, textColor=MUTE)


def band(c, doc):
    c.saveState()
    if doc.page == 1:
        c.setFillColor(GREEN); c.rect(0, H - 1.0 * 72, W, 1.0 * 72, stroke=0, fill=1)
        c.setFillColor(white); c.setFont("Helvetica-Bold", 18)
        c.drawString(M, H - 0.48 * 72, "When Should a Face-Mill Insert Be Replaced?")
        c.setFont("Helvetica", 10)
        c.drawString(M, H - 0.76 * 72, "Technical brief  |  Independent study by Wasima Raisha Hussain")
    else:
        c.setFillColor(GREEN); c.rect(0, H - 0.32 * 72, W, 0.32 * 72, stroke=0, fill=1)
        c.setFillColor(white); c.setFont("Helvetica-Bold", 9)
        c.drawString(M, H - 0.21 * 72, "When Should a Face-Mill Insert Be Replaced?  |  Technical brief")
    c.setFillColor(MUTE); c.setFont("Helvetica", 8)
    c.drawString(M, 0.35 * 72, "Data: NASA Ames / UC Berkeley Mill Data Set (Goebel & Agogino). Code, full report and validation: tool-change-policy repository.")
    c.drawRightString(W - M, 0.35 * 72, f"Page {doc.page} of 3")
    c.restoreState()


def figure(name, width):
    from PIL import Image as PI
    path = FIG / name if not str(name).startswith("/") else Path(name)
    w, h = PI.open(path).size
    return Image(str(path), width=width, height=width * h / w)


def build():
    doc = BaseDocTemplate(str(OUT), pagesize=letter, leftMargin=M, rightMargin=M,
                          title="When Should a Face-Mill Insert Be Replaced?", author="Wasima Raisha Hussain")
    f1 = Frame(M, 0.55 * 72, W - 2 * M, H - 1.15 * 72 - 0.55 * 72, id="f1", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    f2 = Frame(M, 0.55 * 72, W - 2 * M, H - 0.5 * 72 - 0.55 * 72, id="f2", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="first", frames=[f1], onPage=band),
                          PageTemplate(id="later", frames=[f2], onPage=band)])
    from reportlab.platypus import NextPageTemplate, PageBreak
    fw = W - 2 * M
    s = [NextPageTemplate("later")]

    s.append(Paragraph("Simple spindle-current and acoustic sensors did not estimate insert wear better than a model "
                       "built from cutting time and settings. Planned changes beat running inserts to the limit, but "
                       "14 tools could not pick the best plan.", head))

    k = [[Paragraph("0.109 → 0.078", kbig), Paragraph("0 of 2,000", kbig), Paragraph("41 / 41", kbig)],
         [Paragraph("mm wear-estimate error: sensors alone vs. cutting time and settings, on tools the models never saw", klab),
          Paragraph("resampled tool sets where running to the limit was cheapest, once a failure costs over 2.6 tool changes", klab),
          Paragraph("independent SQL checks of the key numbers passed", klab)]]
    kt = Table(k, colWidths=[fw / 3] * 3)
    kt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), MINT), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                            ("TOPPADDING", (0, 0), (-1, 0), 9), ("BOTTOMPADDING", (0, 1), (-1, 1), 9),
                            ("LINEAFTER", (0, 0), (1, -1), 2, white)]))
    s += [kt, Spacer(1, 2)]

    s += [Paragraph("The machine and the problem", h2), Paragraph(
        "A vertical machining center spins a face mill: a cutter body holding replaceable carbide inserts that flattens "
        "large surfaces. Face milling of cast iron and steel is routine for engine blocks, gearboxes, housings and pump "
        "bodies in automotive, agricultural and heavy-equipment work. Inserts wear: changing them too late risks scrapped "
        "parts, too early throws away tool life. Condition monitoring is often sold as the answer; this study asks "
        "whether it beats planning from cutting time and settings, using real wear data.", body)]

    s += [Paragraph("Data and method", h2)]
    for t in ["<b>Data:</b> 16 real tool lives on a Matsuura MC-510V with a 70 mm, 6-insert face mill, cutting cast iron and stainless steel; flank wear measured under a microscope; "
              "spindle current, vibration and acoustic emission sensors. Two corrupted runs were found and removed.",
              "<b>Fair test:</b> every tool was predicted by models that never saw it (leave-one-tool-out).",
              "<b>Decisions, not just accuracy:</b> four replacement policies were replayed tool by tool, counting late changes "
              "and tool life thrown away, with the wear limit at 0.30 mm.",
              "<b>Cost without invented dollars:</b> cost per good cutting minute across failure costs of 1 to 100 tool changes; "
              "each policy's setting chosen on 13 tools and scored on the 14th."]:
        s.append(Paragraph(t, bul, bulletText="•"))

    s += [KeepTogether([figure("fig_mill_wear_and_tradeoff.png", fw * 0.80),
          Paragraph("Figure 1. (a) Flank wear vs. cutting time for each tool: life to the 0.30 mm limit runs from 4.1 to 59.4 min "
                    "depending on settings. (b) Late changes vs. tool life thrown away for each policy across its settings. "
                    "Only two policies reach zero late changes, at a cost of 41 to 45% of insert life.", cap)])]

    s += [PageBreak(), Paragraph("Results", h2)]
    rows = [["Question", "Finding", "Robust?"],
            ["Do these sensors estimate wear better than time and settings?",
             "No. Average error 0.109 mm (sensors) vs 0.078 mm (time + settings); adding sensors gave 0.079 mm.", "Yes, held-out tools"],
            ["Is running inserts to the wear limit ever cheapest?",
             "Not once a failure costs more than about 2.6 tool changes. At 10: 407.8 vs 76.1 to 138.1 per 1,000 good min.",
             "Yes: 0% of 2,000 resampled sets"],
            ["Which planned policy is cheapest?",
             "Time + settings model on the measured tools (76.1 at a failure cost of 10), but it won only 44% of resampled sets.",
             "No: 14 tools can't separate them"],
            ["What does never changing late cost?",
             "41 to 45% of insert life, because tools at identical settings differed by up to 56%.", "Measured on 14 tools"]]
    t = Table([[Paragraph(c, cellb if i == 0 else cell) for c in r] for i, r in enumerate(rows)],
              colWidths=[fw * 0.30, fw * 0.48, fw * 0.22])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), MINT), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("LINEBELOW", (0, 0), (-1, -1), 0.6, LINE), ("TOPPADDING", (0, 0), (-1, -1), 5),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LEFTPADDING", (0, 0), (-1, -1), 5)]))
    s += [t, Spacer(1, 8)]

    s += [KeepTogether([figure("fig_mill_resampling.png", fw),
          Paragraph("Figure 2. Share of 2,000 resampled sets of the 14 tools in which each policy is cheapest. Running to the limit "
                    "(grey) drops to zero above a failure cost of about 2.6 tool changes; no planned policy wins consistently.", cap)])]

    s += [Paragraph("Recommendation", h2)]
    for t in ["<b>Plan insert changes; don't run inserts to the wear limit.</b>",
              "<b>Plan from cutting time and settings.</b> It needs no new hardware: a log of cutting time per insert and each job's settings.",
              "<b>Don't buy condition monitoring based on simple current and acoustic levels</b> for this operation; test any sensor "
              "against this time-and-settings baseline first.",
              "<b>Collect more tool lives per setting</b> before trusting a single best schedule."]:
        s.append(Paragraph(t, bul, bulletText="•"))

    ver = Table([[Paragraph("<b>How the results were verified</b><br/>Leave-one-tool-out models; settings tuned on 13 tools and scored "
                            "on the 14th; 2,000 resamples; 41 of 41 independent SQL checks passed; 5 errors in my own earlier "
                            "analysis caught and corrected. <b>Limits:</b> lab data from one machine and two materials; failure cost "
                            "given as a ratio, not dollars; simple sensor features only.", cell)]], colWidths=[fw])
    ver.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), MINT), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 8),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    s += [Spacer(1, 6), ver]

    # ---------- page 3: illustrative cost scenarios
    CS = Path(__file__).resolve().parent.parent / "cost_scenarios"
    import csv
    O = {r["scenario"]: r for r in csv.DictReader(open(CS / "scenario_results.csv"))}
    I = {r["scenario"]: r for r in csv.DictReader(open(CS / "scenario_inputs.csv"))}
    k = lambda v: f"${float(v)/1000:,.1f}k"
    s += [PageBreak(), Paragraph("What could this save? An illustrative cost scenario", h2), Paragraph(
        "The data has no prices, so every dollar below rests on assumed inputs, labeled as such. The study's held-out cost "
        "curves were priced with public insert list prices and published shop-rate ranges, then scaled to a number of insert "
        "sets worn out per year. Replace the inputs with a shop's own numbers before using the results.", body), Spacer(1, 4)]
    inp = [["Input (per cutter)", "Low", "Middle", "High", "Basis"],
           ["Insert price", *[f"${float(I[x]['price']):.0f}" for x in I], "Kennametal list $35.81 to $43.45; distributor $32.79"],
           ["Edges per insert", *[I[x]["edges"] for x in I], "4 to 8 per Kennametal catalog"],
           ["Change time, min", *[I[x]["change_min"] for x in I], "Assumed"],
           ["Machine rate, $/h", *[I[x]["rate"] for x in I], "Published ranges about $50 to $150/h"],
           ["Scrapped part", *[f"${float(I[x]['part']):,.0f}" for x in I], "Assumed"],
           ["Insert sets per year", *[I[x]["sets_per_yr"] for x in I], "Assumed"],
           ["Late vs. routine change", *[f"{float(O[x]['r']):.1f}x" for x in O], "Computed from the rows above"]]
    ti = Table([[Paragraph(str(c), cellb if i == 0 else cell) for c in r] for i, r in enumerate(inp)],
               colWidths=[fw * 0.24, fw * 0.11, fw * 0.11, fw * 0.11, fw * 0.43])
    ti.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), MINT), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("LINEBELOW", (0, 0), (-1, -1), 0.6, LINE), ("TOPPADDING", (0, 0), (-1, -1), 3),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("LEFTPADDING", (0, 0), (-1, -1), 5)]))
    s += [ti, Spacer(1, 6)]
    s += [KeepTogether([figure(str(CS / "fig_cost_scenarios.png"), fw * 0.92),
          Paragraph("Figure 3. Assumed yearly cost for one cutter under a fixed schedule and under the time + settings model. "
                    "The model is lower in each scenario on the measured tools, but resampling shows the gap is not settled.", cap)])]
    res = [["Yearly saving (assumed costs)", "Low", "Middle", "High", "How sure?"],
           ["Model vs. fixed schedule", *[k(O[x]["model_vs_schedule"]) for x in O],
            f"Not settled: model cheapest in {float(O['Low']['model_win_share'])*100:.0f} to {float(O['High']['model_win_share'])*100:.0f}% of resamples"]]
    tr = Table([[Paragraph(str(c), cellb if i == 0 else cell) for c in r] for i, r in enumerate(res)],
               colWidths=[fw * 0.30, fw * 0.11, fw * 0.11, fw * 0.11, fw * 0.37])
    tr.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), MINT), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("LINEBELOW", (0, 0), (-1, -1), 0.6, LINE), ("TOPPADDING", (0, 0), (-1, -1), 3),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("LEFTPADDING", (0, 0), (-1, -1), 5)]))
    s += [tr, Spacer(1, 6)]
    cav = Table([[Paragraph("<b>Read with care.</b> These are scenarios, not savings: no shop implemented anything. The comparison is "
                            "against a fixed schedule, which is what most shops already do; running inserts to failure is left out "
                            "because in this lab data it is an unrealistically poor baseline. The model\'s advantage is not settled. Lab tool lives were "
                            "4 to 59 min at aggressive roughing settings, so yearly figures depend on the assumed insert sets "
                            "per year, not on measured production data. Sources: Kennametal and distributor price pages; shop "
                            "rate guides (fabcon, lsrpf, swivl); Autodesk and Kennametal on face-milling applications.", cell)]],
                colWidths=[fw])
    cav.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), MINT), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 7),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    s += [cav]
    doc.build(s)
    print("wrote", OUT)


if __name__ == "__main__":
    build()
