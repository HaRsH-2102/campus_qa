"""Builds university_scoring_sheet.xlsx with live formulas: python universities/make_workbook.py"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as col

from score import OPEN_SLOT, WEIGHTS, load, stability, total

HERE = Path(__file__).parent
INK, BLUE, SOFT, PALE = "14213A", "1F4FC4", "5B6780", "EAF0FD"
line, white = Side(style="thin", color="D9DFEA"), Side(style="medium", color="FFFFFF")
book = Workbook()
book.remove(book.active)


def put(s, cell, value, size=11, bold=False, color=INK, fill=None, across="left", up="center", fmt=None, border=True, wrap=True):
    c = s[cell]
    c.value, c.font = value, Font(name="Arial", size=size, bold=bold, color=color)
    c.alignment = Alignment(wrap_text=wrap, vertical=up, horizontal=across, indent=1 if across == "left" and border else 0)
    if fill:
        c.fill = PatternFill("solid", fgColor=fill)
    if border:
        c.border = Border(bottom=line)
    if fmt:
        c.number_format = fmt
    return c


def head(s, row, names, start=2, across=None):
    for i, name in enumerate(names):
        put(s, f"{col(start + i)}{row}", name, bold=True, color="FFFFFF", fill=INK, across=(across or ["left"] * 99)[i])


def title(s, cell, text, color=BLUE):
    put(s, cell, text, size=13, bold=True, color=color, border=False, wrap=False)


def page(name, tab, widths, heading, text, landscape=True):
    s = book.create_sheet(name)
    s.sheet_properties.tabColor, s.sheet_view.showGridLines = tab, False
    for i, w in enumerate(widths, 1):
        s.column_dimensions[col(i)].width = w
    put(s, "B1", heading, size=18, bold=True, border=False, wrap=False)
    put(s, "B2", text, color=SOFT, border=False, wrap=False)
    s.row_dimensions[1].height, s.row_dimensions[2].height = 34, 20
    s.page_setup.orientation, s.page_setup.paperSize = "landscape" if landscape else "portrait", 9
    s.page_setup.fitToWidth, s.page_setup.fitToHeight = 1, 0
    s.sheet_properties.pageSetUpPr.fitToPage = True
    return s


def lines(value, width):
    return -(-len(str(value)) * 1.08 // max(width - 2, 1)) if value and not str(value).startswith("=") else 1


def tall(s, first, last, extra=10):
    for r in range(first, last + 1):
        s.row_dimensions[r].height = max(24, max(lines(c.value, s.column_dimensions[c.column_letter].width) for c in s[r]) * 14.5 + extra)


data, features = load()
scores = total(features, WEIGHTS)
order = sorted(range(len(data)), key=lambda i: -scores[i])
top5_share, _ = stability(features)
end = len(data) + 5  # last row of the All data sheet

FEATURES = [  # plain name, what it means, why it matters, how it is measured
    ("Open to an AI partner", "Has it already signed a big AI deal?", "A campus that has just signed a campus-wide AI deal is a hard sale this year.",
     "No AI deal found = 100. Only a lab, a course or one department = 60. Campus-wide AI deal = 0."),
    ("Students can gain more", "Is there room to improve student results?", "Job preparation and AI interviews help most where results can still improve.",
     "100 minus the NIRF Graduation Outcomes score, then scaled 0 to 100 inside this list."),
    ("Money and teachers", "Can it pay for this and run it?", "On-device AI needs computers, staff and a budget.",
     "NIRF Teaching, Learning and Resources score, scaled 0 to 100."),
    ("Engineering strength", "Is it strong in engineering?", "Coding Pro is for coding students, so the first users are in engineering.",
     "101 minus the NIRF Engineering rank. Not in the top 100 = 0."),
    ("Better than its image", "Is it better than people think?", "Such a university has a reason to want a visible AI story.",
     "NIRF Teaching score minus the NIRF Perception score, scaled 0 to 100."),
]
REASONS = {  # short reason, longer reason, be careful, first talk
    "Kalasalingam": ("Strong in engineering, and no AI deal found.", "The highest ranked university on this list with no AI deal found. It is 28th among universities and 33rd in engineering, so it has the students and the means.",
                     "No deal found does not prove there is none. Ask first.", "Coding Pro offline labs for first year engineering students."),
    "Saveetha": ("Very strong resources, only small AI projects so far.", "It is 13th among universities and has very strong resources, but its public image is weaker than its quality. Its AI work so far is certificates and training, not a campus-wide platform.",
                 "It has a large medical side. Some AI training with AWS is already in place.", "An assistant that keeps clinical teaching data on campus."),
    "Sathyabama": ("No AI deal found, and students have more to gain.", "No AI deal found, and more room than most to improve student results.",
                   "Its resources are below average for this list. It already works with Capgemini and HCL on other topics.", "AI interview and job preparation for final year students."),
    "Siksha": ("Good resources, and the best engineering rank of the five.", "Strong resources, and 22nd in engineering, the best engineering rank in the top five.",
               "It signed a lab agreement with Tech Mahindra in July 2026. Whether it covers AI is not stated.", "A private assistant for its own rules and syllabus."),
    "Symbiosis": ("Good resources, and its own AI institute.", "Good resources and its own AI institute, so it already has people who understand the subject.",
                  "Fifth place is almost a tie with Amrita and Manipal University Jaipur.", "On-device models for its AI institute, with student data kept on campus."),
}
reason = lambda name: next(v for k, v in REASONS.items() if name.startswith(k))

start = page("Start here", BLUE, [2, 7, 40, 24, 13, 50, 3, 62], "25 private universities to approach first",
             "Which private universities in India are the best fit for an AI enabled campus? Only public information was used.", False)
top = page("Top 25", "15803D", [2, 7, 44, 27, 12, 13, 13, 13, 13, 13, 52], "The top 25", "Every score runs from 0 to 100. Darker green means a better fit.")
why = page("Why the top five", "15803D", [2, 7, 34, 34, 46, 42, 40, 17], "Why these five are on top", "With the weights I chose. If you change the weights, the order can change.")
W = page("Features and weights", "D97706", [2, 28, 11, 36, 46, 56], "What I scored, and how much it counts", "Change a blue number and the whole ranking updates by itself.")
how = page("How I did it", "7A879D", [2, 32, 108], "How I did it", "Short answers to the questions a reviewer may ask.")
A = page("All data", "7A879D", [2, 40, 18, 16, 10, 12, 12, 12, 12, 11, 11, 11, 11, 11, 11, 10, 8, 46, 60], "All 33 universities compared",
         "The facts, the calculation and a source link for each. You do not need this page to understand the result.")

# ---- Features and weights
head(W, 4, ["Feature", "Weight", "The question it answers", "Why it matters", "How it is measured"], across=["left", "center", "left", "left", "left"])
for n, (key, (name, asks, matters, measured)) in enumerate(zip(WEIGHTS, FEATURES), 5):
    put(W, f"B{n}", name, bold=True)
    put(W, f"C{n}", WEIGHTS[key], size=14, bold=True, color="0000FF", fill="FFF8DB", across="center")
    for letter, text in zip("DEF", (asks, matters, measured)):
        put(W, f"{letter}{n}", text)
put(W, "B10", "Total", bold=True)
put(W, "C10", "=SUM(C5:C9)", bold=True, across="center")
put(W, "D10", "It does not have to be 100. The score divides by this total.", color=SOFT)
title(W, "B12", "Points for the first feature")
head(W, 13, ["What was found", "Points", "Meaning"], across=["left", "center", "left"])
MEANING = {"none": "No AI deal found in two searches", "partial": "An AI lab, a course, a centre or one department", "campus": "A campus-wide AI deal is already announced"}
for n, (level, points) in enumerate(OPEN_SLOT.items(), 14):
    put(W, f"B{n}", level)
    put(W, f"C{n}", points, bold=True, color="0000FF", fill="FFF8DB", across="center")
    put(W, f"D{n}", MEANING[level])
tall(W, 4, 10)
tall(W, 13, 16, 8)

# ---- All data, with the live calculation
head(A, 5, ["University", "City", "State", "NIRF rank 2025", "Teaching and Resources", "Graduation Outcomes", "Perception", "Engineering rank", "AI deal",
            *[f[0] for f in FEATURES], "Fit score", "Place", "What was found on AI", "Source"], across=["left"] * 3 + ["center"] * 13 + ["left"] * 2)
ref = "'Features and weights'!"
for n, r in enumerate(data, 6):
    facts = [r["name"], r["city"], r["state"], int(r["nirf_univ_rank"]), float(r["tlr"]), float(r["go"]), float(r["pr"]),
             int(r["nirf_engg_rank"]) if r["nirf_engg_rank"] else "none", r["ai_deal_level"]]
    for i, value in enumerate(facts, 2):
        put(A, f"{col(i)}{n}", value, size=10, bold=i == 2, color="0000FF" if i > 4 else INK, across="center" if i > 4 else "left", fmt="0.0" if i in (6, 7, 8) else None)
    span = lambda c: f"${c}$6:${c}${end}"
    gap, gaps = f"(F{n}-H{n})", f"({span('F')}-{span('H')})"
    formulas = [f"=INDEX({ref}$C$14:$C$16,MATCH(J{n},{ref}$B$14:$B$16,0))",
                f"=100*(MAX({span('G')})-G{n})/(MAX({span('G')})-MIN({span('G')}))",
                f"=100*(F{n}-MIN({span('F')}))/(MAX({span('F')})-MIN({span('F')}))",
                f"=IF(ISNUMBER(I{n}),101-I{n},0)",
                f"=100*({gap}-SUMPRODUCT(MIN({gaps})))/(SUMPRODUCT(MAX({gaps}))-SUMPRODUCT(MIN({gaps})))",
                "=(" + "+".join(f"{c}{n}*{ref}$C${k}" for k, c in enumerate("KLMNO", 5)) + f")/{ref}$C$10",
                f"=RANK(P{n},{span('P')})+COUNTIF($P$6:P{n},P{n})-1"]
    for i, formula in enumerate(formulas, 11):
        put(A, f"{col(i)}{n}", formula, size=10, bold=i > 15, across="center", fmt="0.0" if i == 16 else "0")
    put(A, f"R{n}", r["ai_deal_note"], size=10)
    put(A, f"S{n}", r["ai_deal_source"], size=10, color="0563C1").hyperlink = r["ai_deal_source"]
tall(A, 5, end, 8)
A.row_dimensions[5].height = 46
A.freeze_panes, A.print_title_rows = "C6", "5:5"
pick = lambda c, place: f"=INDEX('All data'!${c}$6:${c}${end},MATCH({place},'All data'!$Q$6:$Q${end},0))"

# ---- Top 25
head(top, 4, ["Place", "University", "City and state", "Fit score", *[f[0] for f in FEATURES], "What was found on AI"], across=["center", "left", "left"] + ["center"] * 6 + ["left"])
notes = {i: r["ai_deal_note"] for i, r in enumerate(data)}
for n in range(5, 30):
    place = f"$B{n}"
    put(top, f"B{n}", n - 4, bold=True, across="center")
    put(top, f"C{n}", pick("B", place), bold=True)
    put(top, f"D{n}", pick("C", place) + '&", "&' + pick("D", place)[1:], size=10, color=SOFT)
    put(top, f"E{n}", pick("P", place), bold=True, across="center", fmt="0.0", size=12)
    for letter, source in zip("FGHIJ", "KLMNO"):
        put(top, f"{letter}{n}", pick(source, place), across="center", fmt="0")
    put(top, f"K{n}", pick("R", place), size=10)
    top.row_dimensions[n].height = 34 if len(data[order[n - 5]]["name"]) > 38 or len(notes[order[n - 5]]) > 50 else 25
    if n < 10:
        for letter in "BC":
            top[f"{letter}{n}"].fill = PatternFill("solid", fgColor=PALE)
top.row_dimensions[4].height, top.page_setup.fitToHeight = 36, 1
top.conditional_formatting.add("F5:J29", ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF", end_type="num", end_value=100, end_color="7CCB98"))
top.conditional_formatting.add("E5:E29", DataBarRule(start_type="num", start_value=0, end_type="num", end_value=100, color="A9C1F5"))
top.freeze_panes, top.print_title_rows = "D5", "4:4"

# ---- Why the top five
head(why, 4, ["Place", "University", "In one line", "Why it is here", "Be careful about", "What to talk about first", "Stays in the top five"], across=["center", "left", "left", "left", "left", "left", "center"])
for n, i in enumerate(order[:5], 5):
    short, long, careful, talk = reason(data[i]["name"])
    for letter, value in zip("BCDEFGH", (n - 4, data[i]["name"], short, long, careful, talk, round(top5_share[i]) / 100)):
        put(why, f"{letter}{n}", value, bold=letter in "BCH", across="center" if letter in "BH" else "left", fmt="0%" if letter == "H" else None)
tall(why, 4, 9, 14)
put(why, "B11", "Stays in the top five: I changed all the weights at random, by up to half, 5,000 times. This shows how often each one stayed in the top five.", color=SOFT, border=False, wrap=False)
put(why, "B12", "Just behind: " + " and ".join(f"{data[i]['name']} ({top5_share[i]:.0f}%)" for i in order[5:7]) + ". Places 5 to 7 are almost a tie.", color=SOFT, border=False, wrap=False)

# ---- How I did it
for n, (a, b) in enumerate([
    ("Which universities were compared?", "33 private universities from the NIRF 2025 University top 100. NIRF is the Government of India ranking. The 2025 edition was the latest on its official site on 27 December 2026."),
    ("Where do the numbers come from?", "The NIRF 2025 University and Engineering rankings: nirfindia.org/Rankings/2025/UniversityRanking.html and EngineeringRanking.html. The source of each AI deal is linked on the All data page."),
    ("How were AI deals found?", "Public web searches, in two rounds. The second round corrected 8 entries. Some rest on a news story or a listing site instead of the university's own page. Finding no deal does not prove that there is none."),
    ("Who did the research?", "Claude (AI) collected the public data, suggested the features and weights, and wrote the first draft. The weights are a judgement, not a fact."),
    ("Who is missing?", "Universities ranked 101 to 200 have no published scores, so they could not be compared. BITS Pilani, BIT Mesra, Avinashilingam and mostly medical universities were left out. The partner universities on the Coding Pro website are not in this group."),
    ("What was not measured?", "Budget, who decides, current contracts and real interest are not public. Whether each university has an AI degree was not checked."),
    ("Was any university contacted?", "No."),
    ("What would make it better?", "Reducate's own sales history. Even 20 past yes and no answers would show which features really matter, and the weights could be learned instead of chosen.")], 4):
    put(how, f"B{n}", a, bold=True, up="top")
    put(how, f"C{n}", b, up="top")
tall(how, 4, 11)

# ---- Start here
S = start
title(S, "B4", "The top five")
head(S, 5, ["Place", "University", "City", "Fit score", "Why, in one line"], across=["center", "left", "left", "center", "left"])
for n in range(6, 11):
    put(S, f"B{n}", n - 5, bold=True, across="center", size=13, color=BLUE)
    put(S, f"C{n}", pick("B", f"$B{n}"), bold=True)
    put(S, f"D{n}", pick("C", f"$B{n}") + '&", "&' + pick("D", f"$B{n}")[1:], size=10, color=SOFT)
    put(S, f"E{n}", pick("P", f"$B{n}"), bold=True, across="center", fmt="0", size=13, fill=PALE)
    put(S, f"F{n}", f"=IFERROR(INDEX('Why the top five'!$D$5:$D$9,MATCH(C{n},'Why the top five'!$C$5:$C$9,0)),\"See the All data page\")")
    S.row_dimensions[n].height = 36
S.row_dimensions[5].height = 26
title(S, "B12", "The main idea")
for n, text in enumerate(["The best ranked universities are often not the best fit, because several already have a campus-wide AI deal.",
                          "I looked for three things together: good resources, a clear need, and no big AI deal yet."], 13):
    S.merge_cells(f"B{n}:F{n}")
    put(S, f"B{n}", text, border=False)
    S.row_dimensions[n].height = 21
title(S, "B16", "How the score works")
head(S, 17, ["", "Feature", "", "Weight", "The question it answers"], across=["left", "left", "left", "center", "left"])
for n, (k, f) in enumerate(zip(range(5, 10), FEATURES), 18):
    put(S, f"B{n}", n - 17, bold=True, across="center", color=BLUE)
    put(S, f"C{n}", f[0], bold=True)
    put(S, f"D{n}", None)
    put(S, f"E{n}", f"={ref}C{k}/{ref}$C$10", bold=True, across="center", fmt="0%")
    put(S, f"F{n}", f[1])
    S.row_dimensions[n].height = 24
S.row_dimensions[17].height = 26
S.merge_cells("B23:F23")
put(S, "B23", "Each university gets 0 to 100 on each feature. The fit score is the weighted average.", color=SOFT, border=False)
S.row_dimensions[23].height = 24
title(S, "B25", "Please keep in mind")
for n, text in enumerate(["The weights are my judgement. You can change them on the Features and weights page.", "Places 5 to 7 are almost a tie.",
                          "Finding no AI deal does not prove that there is none, so ask first."], 26):
    S.merge_cells(f"B{n}:F{n}")
    put(S, f"B{n}", text, border=False)
    S.row_dimensions[n].height = 21
title(S, "H25", "Where to look next")
for n, (tab, text) in enumerate([("Top 25", "the full ranked list"), ("Why the top five", "reasons, cautions and a first talk"), ("Features and weights", "change the weights here"), ("How I did it", "sources and limits")], 26):
    put(S, f"H{n}", f"{tab}: {text}", size=10, color=BLUE).hyperlink = f"#'{tab}'!A1"
S.row_dimensions[29].height = 21
S.print_area = "A1:H30"

chart = BarChart()
chart.type, chart.gapWidth, chart.style = "bar", 45, 10
chart.title, chart.height, chart.width, chart.roundedCorners = "Fit score of the top 10", 11.8, 11.2, False
chart.add_data(Reference(top, min_col=5, min_row=5, max_row=14))
chart.set_categories(Reference(top, min_col=3, min_row=5, max_row=14))
chart.series[0].graphicalProperties.solidFill = "3B6BD6"
chart.series[0].dLbls = DataLabelList(showVal=True, showSerName=False, showCatName=False, showLegendKey=False, showPercent=False, numFmt="0")
chart.legend, chart.title.overlay = None, False
chart.x_axis.delete, chart.y_axis.delete, chart.y_axis.majorGridlines, chart.x_axis.scaling.orientation = False, True, None, "maxMin"
chart.y_axis.scaling.min, chart.y_axis.scaling.max = 0, 80
S.add_chart(chart, "H4")
book.active = 0
book.save(HERE / "university_scoring_sheet.xlsx")
print("Saved")
