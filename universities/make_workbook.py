"""Builds university_scoring_sheet.xlsx with live formulas: python universities/make_workbook.py"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as col

from score import OPEN_SLOT, WEIGHTS, load, stability, total

HERE = Path(__file__).parent
line = Border(bottom=Side(style="thin", color="D5DAE3"))
BLUE = "0000FF"
book = Workbook()


def put(sheet, cell, value, bold=False, size=10, color="000000", fill=None, wrap=True, fmt=None, across="left"):
    c = sheet[cell]
    c.value = value
    c.font = Font(name="Arial", size=size, bold=bold, color=color)
    c.alignment = Alignment(wrap_text=wrap, vertical="top", horizontal=across)
    if fill:
        c.fill = PatternFill("solid", fgColor=fill)
    if fmt:
        c.number_format = fmt
    return c


def header(sheet, row, names):
    for i, name in enumerate(names, 1):
        put(sheet, f"{col(i)}{row}", name, bold=True, color="FFFFFF", fill="1F3A68")


def widths(sheet, sizes):
    for i, size in enumerate(sizes, 1):
        sheet.column_dimensions[col(i)].width = size


def landscape(sheet):
    sheet.page_setup.orientation, sheet.page_setup.paperSize = "landscape", 9
    sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.sheet_view.showGridLines = False


data, features = load()
order = sorted(range(len(data)), key=lambda i: -total(features, WEIGHTS)[i])
top5_share, _ = stability(features)
last = len(data) + 1

top, why, weights, scoring, notes = (book.active, book.create_sheet("Why the top five"), book.create_sheet("Features and weights"),
                                     book.create_sheet("Scoring"), book.create_sheet("Method and limits"))
top.title = "Top 25"

# Features and weights: the only cells to change
put(weights, "A1", "Five features. Change the blue numbers and the whole ranking updates.", bold=True, size=13, wrap=False)
header(weights, 3, ["Feature", "Weight", "Why it is here", "How it is measured", "Source"])
explain = [
    ("Open slot for an AI partner", "A campus that just signed a campus-wide AI deal is a hard sale this year. One with no deal, or only a lab or a course, still has room.",
     "No AI deal found = 100. A lab, course or single department = 60. Campus-wide AI deal = 0.", "University websites and news, one link per university"),
    ("Room to improve student outcomes", "Coding Pro and AI interviews help students get jobs. A university with weaker outcomes has more to gain.",
     "100 minus the NIRF Graduation Outcomes score, scaled 0 to 100 inside this list", "NIRF 2025"),
    ("Resources to pay for and run it", "On-device AI needs computers, staff and a budget.",
     "NIRF Teaching, Learning and Resources score, which includes spending per student and faculty strength. Scaled 0 to 100.", "NIRF 2025"),
    ("Engineering strength", "Coding Pro is for coding students, so the first users are in engineering.",
     "101 minus the NIRF Engineering rank. Not ranked in the top 100 = 0.", "NIRF 2025"),
    ("Reputation gap", "A university that is better than people think has a reason to want a visible AI campus story.",
     "Teaching and Resources score minus the NIRF Perception score, scaled 0 to 100", "NIRF 2025"),
]
for n, (key, row) in enumerate(zip(WEIGHTS, explain), 4):
    put(weights, f"A{n}", row[0], bold=True)
    put(weights, f"B{n}", WEIGHTS[key], color=BLUE, across="right")
    for letter, text in zip("CDE", row[1:]):
        put(weights, f"{letter}{n}", text)
    for letter in "ABCDE":
        weights[f"{letter}{n}"].border = line
put(weights, "A9", "Total", bold=True)
put(weights, "B9", "=SUM(B4:B8)", bold=True, across="right")
put(weights, "C9", "The fit score divides by this total, so the weights do not have to add up to 100.")
header(weights, 11, ["Open slot level", "Points", "Meaning"])
meaning = {"none": "No AI partnership found in two searches", "partial": "An AI lab, course, centre or single department agreement",
           "campus": "A campus-wide AI agreement or platform is already announced"}
for n, (level, points) in enumerate(OPEN_SLOT.items(), 12):
    put(weights, f"A{n}", level)
    put(weights, f"B{n}", points, color=BLUE, across="right")
    put(weights, f"C{n}", meaning[level])
put(weights, "A16", "The weights are my judgement, not a fact. The last column of the sheet Why the top five shows how much they matter.", wrap=False)
widths(weights, [32, 10, 55, 55, 34])

# Scoring: raw facts and formulas for all 33
header(scoring, 1, ["University", "City", "State", "NIRF 2025 University rank", "Teaching and Resources (TLR)", "Graduation Outcomes (GO)",
                    "Perception (PR)", "NIRF 2025 Engineering rank", "AI deal level", "Open slot", "Outcome room", "Resources",
                    "Engineering", "Reputation gap", "Fit score", "Rank", "What was found on AI deals", "Source of AI deal"])
for n, r in enumerate(data, 2):
    facts = [r["name"], r["city"], r["state"], int(r["nirf_univ_rank"]), float(r["tlr"]), float(r["go"]), float(r["pr"]),
             int(r["nirf_engg_rank"]) if r["nirf_engg_rank"] else "not ranked", r["ai_deal_level"]]
    for i, value in enumerate(facts, 1):
        put(scoring, f"{col(i)}{n}", value, color=BLUE if i > 3 else "000000", fmt="0.00" if i in (5, 6, 7) else None)
    gap, gaps = f"(E{n}-G{n})", f"($E$2:$E${last}-$G$2:$G${last})"
    formulas = [f"=INDEX('Features and weights'!$B$12:$B$14,MATCH(I{n},'Features and weights'!$A$12:$A$14,0))",
                f"=100*(MAX($F$2:$F${last})-F{n})/(MAX($F$2:$F${last})-MIN($F$2:$F${last}))",
                f"=100*(E{n}-MIN($E$2:$E${last}))/(MAX($E$2:$E${last})-MIN($E$2:$E${last}))",
                f"=IF(ISNUMBER(H{n}),101-H{n},0)",
                f"=100*({gap}-SUMPRODUCT(MIN({gaps})))/(SUMPRODUCT(MAX({gaps}))-SUMPRODUCT(MIN({gaps})))",
                f"=(J{n}*'Features and weights'!$B$4+K{n}*'Features and weights'!$B$5+L{n}*'Features and weights'!$B$6"
                f"+M{n}*'Features and weights'!$B$7+N{n}*'Features and weights'!$B$8)/'Features and weights'!$B$9",
                f"=RANK(O{n},$O$2:$O${last})+COUNTIF($O$2:O{n},O{n})-1"]
    for i, formula in enumerate(formulas, 10):
        put(scoring, f"{col(i)}{n}", formula, bold=i > 14, fmt="0.0" if i < 16 else "0", across="right")
    put(scoring, f"Q{n}", r["ai_deal_note"])
    put(scoring, f"R{n}", r["ai_deal_source"], color="0563C1").hyperlink = r["ai_deal_source"]
    for i in range(1, 19):
        scoring[f"{col(i)}{n}"].border = line
widths(scoring, [40, 18, 16, 11, 12, 12, 11, 12, 10, 9, 10, 11, 12, 11, 8, 7, 46, 60])
scoring.freeze_panes, scoring.auto_filter.ref = "B2", f"A1:R{last}"

# Top 25: looks up rank 1 to 25 on the scoring sheet
put(top, "A1", "25 private universities that best fit an AI enabled campus", bold=True, size=15, wrap=False)
put(top, "A2", "The best ranked universities are not the best fit: several already have campus-wide AI deals. This list looks for good resources, a clear need and an open slot.", wrap=False)
header(top, 4, ["Rank", "University", "City", "State", "Fit score (0 to 100)", "Open slot", "Outcome room", "Resources",
                "Engineering", "Reputation gap", "NIRF 2025 University rank", "What was found on AI deals"])
for n in range(5, 30):
    put(top, f"A{n}", n - 4, bold=True, across="right")
    for letter, source, fmt in zip("BCDEFGHIJKL", "ABCOJKLMNDQ", [None] * 3 + ["0.0"] + ["0"] * 6 + [None]):
        put(top, f"{letter}{n}", f"=INDEX(Scoring!${source}$2:${source}${last},MATCH($A{n},Scoring!$P$2:$P${last},0))",
            bold=letter in "BE", fmt=fmt, across="right" if letter in "EFGHIJK" else "left")
    top.row_dimensions[n].height = 27
    for letter in "ABCDEFGHIJKL":
        top[f"{letter}{n}"].border = line
        if n < 10:
            top[f"{letter}{n}"].fill = PatternFill("solid", fgColor="E4EDFB")
put(top, "A31", "All features run from 0 to 100, and higher means a better fit. Sources and links are on the Scoring sheet. Only public information was used and no university was contacted.", wrap=False)
widths(top, [6, 42, 19, 16, 11, 9, 10, 11, 12, 11, 12, 52])
top.freeze_panes = "C5"

# Why the top five
put(why, "A1", "Why these five are on top (with the original weights)", bold=True, size=15, wrap=False)
header(why, 3, ["Rank", "University", "Why it is here", "What to be careful about", "A first conversation could be about", "In the top five when weights change"])
reasons = {
    "Kalasalingam": ("The highest ranked university on this list with no AI deal found. It is ranked 28 among universities and 33 in engineering, so it has both the students and the means.",
                     "No deal found does not prove there is none. Ask first.", "Coding Pro offline labs for first year engineering students."),
    "Saveetha": ("Very strong resources (NIRF 13) but a modest Perception score of 34.5. Its AI work so far is certification and training, not a campus-wide platform.",
                 "Large medical side. Some AI training is already in place with AWS.", "An assistant that keeps clinical teaching data on campus."),
    "Sathyabama": ("No AI deal found, and more room than most to improve outcomes (NIRF outcomes score 68.96).",
                   "Resources are below average for this list and engineering is ranked 67. It already works with Capgemini and HCL on other topics.",
                   "AI interview and job preparation for final year students."),
    "Siksha": ("Strong on resources (75.45) and ranked 22 in engineering, the strongest engineering rank in the top five.",
               "Signed a lab agreement with Tech Mahindra in July 2026. Whether it covers AI is not stated.", "A private campus assistant over its own regulations and syllabus."),
    "Symbiosis": ("Good resources, an engineering faculty and its own AI institute, so it already has people who understand the subject.",
                  "Fifth place is not stable. Amrita and Manipal University Jaipur score almost the same.", "On-device models for its AI institute, where student data stays on campus."),
}
for n, i in enumerate(order[:5], 4):
    name = data[i]["name"]
    reason = next(text for key, text in reasons.items() if name.startswith(key))
    for letter, value in zip("ABCDEF", [n - 3, name, *reason, round(top5_share[i]) / 100]):
        put(why, f"{letter}{n}", value, bold=letter in "AB", fmt="0%" if letter == "F" else None).border = line
put(why, "A10", "Last column: all five weights were changed at random by up to half, 5,000 times (universities/score.py). "
                "It shows how often each university stayed in the top five.", wrap=False)
put(why, "A11", "Close behind: " + ", ".join(f"{data[i]['name']} ({top5_share[i]:.0f}%)" for i in order[5:7]) + ".", wrap=False)
widths(why, [6, 34, 48, 42, 38, 18])

# Method and limits
put(notes, "A1", "Method and limits", bold=True, size=15, wrap=False)
texts = [
    ("Who was considered", "33 private and private deemed universities from the NIRF 2025 University top 100, with their published scores. NIRF 2025 was the latest edition on the official site when this was made (27 December 2026)."),
    ("Who is missing", "Universities ranked 101 to 200 have no published scores, so they could not be compared. BITS Pilani, BIT Mesra, Avinashilingam and mostly medical universities were left out. Universities that Coding Pro already lists as partners are not in this pool."),
    ("AI deals", "Found through public web searches in two rounds. The second round corrected 8 entries from none to partial. Some entries rest on a news story or a third party listing instead of the university's own site. None found is not proof that none exists."),
    ("Not measured", "Budget, decision makers, existing contracts and interest were not public, so they are not in the score. Whether each university runs an AI degree was not checked."),
    ("How stable it is", "First place stayed in the top five in every test. Fifth place did so in only about one of five, so read places 5 to 7 as a tie."),
    ("What would improve it", "Reducate's own sales history. Even 20 past yes and no answers from universities would show which features really predict interest, and the weights could then be learned instead of chosen."),
    ("NIRF source", "https://www.nirfindia.org/Rankings/2025/UniversityRanking.html and https://www.nirfindia.org/Rankings/2025/EngineeringRanking.html"),
    ("Colours", "Blue figures are facts or choices typed in. Black figures are calculated."),
]
for n, (title, text) in enumerate(texts, 3):
    put(notes, f"A{n}", title, bold=True).border = line
    put(notes, f"B{n}", text).border = line
widths(notes, [24, 120])

for sheet in book:
    landscape(sheet)
scoring.print_title_rows = "1:1"
book.save(HERE / "university_scoring_sheet.xlsx")
print("Saved", HERE / "university_scoring_sheet.xlsx")
