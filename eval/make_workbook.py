"""Builds evaluation_sheet.xlsx from the saved results and the marks: python eval/make_workbook.py"""
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as col

from marks import MARKS, NOTES, ROUND_2, ROUND_2_NOTES

HERE = Path(__file__).parent
WORDS = {"C": "Correct", "P": "Partly correct", "N": "No answer", "M": "Made up"}
TYPES = {"easy": "Easy", "hard": "Hard", "not_in_doc": "Not in document"}
FILLS = {"Correct": "DDF1E3", "Partly correct": "FFF1C9", "No answer": "E8EAEE", "Made up": "F9D9D5"}
BEFORE, AFTER, HYBRID, CPU = MARKS

results = {name: json.loads((HERE / f"results_{name}.json").read_text(encoding="utf-8")) for name in [*MARKS, *ROUND_2]}
questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
rows = {name: {r["id"]: r for r in data["rows"]} for name, data in results.items()}

line = Border(bottom=Side(style="thin", color="D5DAE3"))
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


def header(sheet, row, names, start=1):
    for i, name in enumerate(names, start):
        put(sheet, f"{col(i)}{row}", name, bold=True, color="FFFFFF", fill="1F3A68")


def widths(sheet, sizes):
    for i, size in enumerate(sizes, 1):
        sheet.column_dimensions[col(i)].width = size


def colour_marks(sheet, area):
    first = area.split(":")[0]
    for word, fill in FILLS.items():
        sheet.conditional_formatting.add(area, FormulaRule([f'{first}="{word}"'], fill=PatternFill("solid", bgColor=fill)))


def landscape(sheet):
    sheet.page_setup.orientation, sheet.page_setup.paperSize = "landscape", 9
    sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.sheet_view.showGridLines = False


# Sheet 2: every question with both answers
sheet = book.create_sheet("All 25 questions")
header(sheet, 1, ["ID", "Type", "Question", "Correct answer", "PDF pages with the answer", "Answer before", "Mark before",
                  "Answer after", "Mark after", "What went wrong or changed", "PDF pages it cited (after)",
                  "Quote check (after)", "Seconds before", "Seconds after"])
for n, q in enumerate(questions, 2):
    b, a = rows[BEFORE][q["id"]], rows[AFTER][q["id"]]
    check = "Refused, nothing to check" if a["refused"] else (
        "Passed" if a["quotes"] and all(x["verified"] for x in a["quotes"]) else "Warning shown")
    values = [q["id"], TYPES[q["type"]], q["question"], q["expected"].replace("NOT IN DOCUMENT", "Not in the document"),
              ", ".join(map(str, q["pages"])) or "none", b["answer"], WORDS[MARKS[BEFORE][q["id"]]],
              a["answer"], WORDS[MARKS[AFTER][q["id"]]], NOTES.get(q["id"]),
              ", ".join(map(str, sorted(set(a["pages_cited"])))) or "none", check, b["seconds"], a["seconds"]]
    for i, value in enumerate(values, 1):
        put(sheet, f"{col(i)}{n}", value, fmt="0.0" if i > 12 else None, across="right" if i > 12 else "left").border = line
widths(sheet, [6, 12, 34, 32, 13, 36, 13, 38, 13, 38, 13, 14, 9, 9])
colour_marks(sheet, "G2:G26")
colour_marks(sheet, "I2:I26")
sheet.freeze_panes, sheet.auto_filter.ref = "D2", "A1:N26"
landscape(sheet)
sheet.print_title_rows = "1:1"

# Sheet 3: the two extra runs
extra = book.create_sheet("Extra runs")
put(extra, "A1", "Two more runs with the after version. Neither is used in the before and after table.", bold=True, size=12, wrap=False)
put(extra, "A2", "Hybrid search adds a second model that compares meanings. CPU only switches the graphics card off.", wrap=False)
header(extra, 4, ["ID", "Question", "Answer with hybrid search", "Mark hybrid", "Seconds hybrid",
                  "Answer on CPU only", "Mark CPU", "Seconds CPU"])
for n, q in enumerate(questions, 5):
    h, c = rows[HYBRID][q["id"]], rows[CPU][q["id"]]
    for i, value in enumerate([q["id"], q["question"], h["answer"], WORDS[MARKS[HYBRID][q["id"]]], h["seconds"],
                               c["answer"], WORDS[MARKS[CPU][q["id"]]], c["seconds"]], 1):
        put(extra, f"{col(i)}{n}", value, fmt="0.0" if i in (5, 8) else None, across="right" if i in (5, 8) else "left").border = line
widths(extra, [6, 38, 48, 14, 10, 48, 14, 10])
colour_marks(extra, "D5:D29")
colour_marks(extra, "G5:G29")
extra.freeze_panes = "C5"
landscape(extra)

# Sheet 1: the summary, calculated from the other two
top = book.active
top.title = "Summary"
put(top, "A1", "Campus Desk evaluation: 25 questions, before and after one change", bold=True, size=15, wrap=False)
put(top, "A2", "Document: AICTE Model Curriculum, B.Tech AI and Data Science (157 pages). Model: IBM Granite 4.0 Micro, "
               "3.4 billion parameters, running on the laptop.", wrap=False)
put(top, "A3", "The one change: before, the model answered and added a page reference. After, it must first copy the line "
               "it relies on, then answer.", wrap=False)

Q = "'All 25 questions'!"
columns = {"B": (f"{Q}$G$2:$G$26", f"{Q}$M$2:$M$26", BEFORE), "C": (f"{Q}$I$2:$I$26", f"{Q}$N$2:$N$26", AFTER),
           "E": ("'Extra runs'!$D$5:$D$29", "'Extra runs'!$E$5:$E$29", HYBRID),
           "F": ("'Extra runs'!$G$5:$G$29", "'Extra runs'!$H$5:$H$29", CPU)}
kind = f"{Q}$B$2:$B$26"
header(top, 5, ["Measure", "Before", "After", "Change", "Extra: hybrid search", "Extra: CPU only"])
for letter in "BCDEF":
    top[f"{letter}5"].alignment = Alignment(horizontal="right", vertical="top", wrap_text=True)
table = [("Accuracy (fully correct answers out of 25)", "0%", lambda m, s: f'=COUNTIF({m},"Correct")/COUNTA({m})'),
         ("Easy questions correct (of 10)", "0", lambda m, s: f'=COUNTIFS({kind},"Easy",{m},"Correct")'),
         ("Hard questions correct (of 10)", "0", lambda m, s: f'=COUNTIFS({kind},"Hard",{m},"Correct")'),
         ("Not in document: correctly refused (of 5)", "0", lambda m, s: f'=COUNTIFS({kind},"Not in document",{m},"Correct")'),
         ("Partly correct", "0", lambda m, s: f'=COUNTIF({m},"Partly correct")'),
         ("No usable answer", "0", lambda m, s: f'=COUNTIF({m},"No answer")'),
         ("Made something up (count)", "0", lambda m, s: f'=COUNTIF({m},"Made up")'),
         ("Made something up (share of 25)", "0%", lambda m, s: f'=COUNTIF({m},"Made up")/COUNTA({m})'),
         ("Average response time (seconds)", "0.0", lambda m, s: f"=AVERAGE({s})"),
         ("Slowest response (seconds)", "0.0", lambda m, s: f"=MAX({s})")]
for n, (name, fmt, formula) in enumerate(table, 6):
    put(top, f"A{n}", name).border = line
    for letter, (mark, seconds, _) in columns.items():
        put(top, f"{letter}{n}", formula(mark, seconds), bold=letter == "C", fmt=fmt, across="right").border = line
    put(top, f"D{n}", f"=C{n}-B{n}", fmt='+0" points";-0" points";0' if fmt == "0%" else f"+{fmt};-{fmt};0", across="right").border = line
    if fmt == "0%":
        top[f"D{n}"].value = f"=(C{n}-B{n})*100"
n = 16
put(top, f"A{n}", "Peak memory, RAM (GB)").border = line
for letter, (_, _, name) in columns.items():
    put(top, f"{letter}{n}", results[name]["summary"]["peak_ram_mb"] / 1000, color="0000FF", bold=letter == "C", fmt="0.0", across="right").border = line
put(top, f"D{n}", f"=C{n}-B{n}", fmt="+0.0;-0.0;0", across="right").border = line

put(top, "A18", "What the numbers say", bold=True, size=12)
QC = f"{Q}$L$2:$L$26"
AM = f"{Q}$I$2:$I$26"
says = [
    '="Accuracy rose from "&TEXT(B6,"0%")&" to "&TEXT(C6,"0%")&". Easy questions went from "&B7&" to "&C7&" out of 10."',
    '="It also got more confident when wrong: made up answers went from "&B12&" to "&C12&". H05, H06, H09 and N04 were incomplete or correct before and are now stated wrongly. This is the cost of the change."',
    f'="The app checks each quoted line against the PDF. The check raised a warning on "&COUNTIFS({QC},"Warning shown",{AM},"Made up")&" of the "&C12&" made up answers, and also on "&COUNTIFS({QC},"Warning shown",{AM},"Correct")&" correct ones. It helps, but it is not proof."',
    '="Adding a second search model did not help ("&TEXT(E6,"0%")&" correct, slower), so the simpler version ships."',
    '="Without a graphics card the average answer takes "&TEXT(F14,"0")&" seconds and accuracy was "&TEXT(F6,"0%")&". Small rounding differences between processors change a few answers."',
]
for n, text in enumerate(says, 19):
    top.merge_cells(f"A{n}:F{n}")
    put(top, f"A{n}", text)
    top.row_dimensions[n].height = 29 if n == 20 else 16

put(top, "A25", "Three worst failures, and what I would fix next", bold=True, size=12, wrap=False)
header(top, 26, ["Failure", "What it said", "", "What is true", "", "Next fix"])
for row, texts in enumerate([
    ("N04, attendance rule. Worst, because it cites a real page and passes the quote check.",
     "At least 40% attendance is needed to avoid the FR grade.",
     "The document gives no attendance percentage. 40% is the pass mark.",
     "Add a second check: does the quoted line talk about the thing asked? If not, refuse."),
    ("H05 and H06, conflicts inside the document.",
     "Design Thinking is in Semester II and Project II is 7 credits. The document is consistent.",
     "Design Thinking is also listed in Semester I (page 25). Project II is also 7.5 credits (page 125).",
     "Collect every mention of a course code first, compare them in code, and show any conflict."),
    ("H07, comparing semester totals.",
     "Highest is Semester IV with 16 credits, lowest is Semester III with 5.5.",
     "Highest is Semester III with 27.5, lowest is Semester VIII with 16.",
     "Read the credit tables into rows and columns, and let code do the comparing.")], 27):
    for letter, end, text in zip("ABDF", "ACEF", texts):
        if letter != end:
            top.merge_cells(f"{letter}{row}:{end}{row}")
        put(top, f"{letter}{row}", text)
    for letter in "ABCDEF":
        top[f"{letter}{row}"].border = line
    top.row_dimensions[row].height = 45

put(top, "A31", "How it was measured", bold=True, size=12)
how = ["The 25 questions and their answers were written and saved before the assistant was run even once. Prompt changes were tried on 7 separate practice questions, not on these 25.",
       "Claude (AI) drafted the questions and gave the first marks by comparing each answer with the PDF page. Correct means fully correct. Made up means stated as fact when the document says otherwise, which includes misread tables.",
       "25 questions is a small test: one answer moves the score by 4 points. Run the same test again with eval/evaluate.py.",
       "Laptop: Intel i7-14650HX, 16 GB RAM, NVIDIA RTX 4060 8 GB, Windows 11, plugged in. On battery the same answers were about 3 times slower. Memory is main memory (RAM) of the model process and does not include graphics card memory. Blue figures were measured by the test script and typed in."]
for n, text in enumerate(how, 32):
    top.merge_cells(f"A{n}:F{n}")
    put(top, f"A{n}", text)
    top.row_dimensions[n].height = 29
widths(top, [46, 17, 17, 21, 21, 36])
landscape(top)

# Sheet 2: round 2, after fixing the causes of the failures
new = book.create_sheet("Improved version", 1)
unseen = json.loads((HERE / "unseen_questions.json").read_text(encoding="utf-8"))
put(new, "A1", "Round 2: fixing the causes, then testing on questions neither version had seen", bold=True, size=15, wrap=False)
put(new, "A2", "First version = the After version on the Summary sheet. The 20 new questions were saved before the improved version was written, and it was tested on them once.", wrap=False)
FIRST_Q, LAST_Q = 26, 26 + len(questions) - 1
FIRST_U, LAST_U = LAST_Q + 1, LAST_Q + len(unseen)
header(new, 4, ["", "", "Measure", "Original 25: first version", "Original 25: improved", "Unseen 20: first version",
                "Unseen 20: improved", "All 45: first version", "All 45: improved", "All 45: improved, CPU only"])
areas = {"D": ("F", "K", FIRST_Q, LAST_Q), "E": ("H", "L", FIRST_Q, LAST_Q), "F": ("F", "K", FIRST_U, LAST_U),
         "G": ("H", "L", FIRST_U, LAST_U), "H": ("F", "K", FIRST_Q, LAST_U), "I": ("H", "L", FIRST_Q, LAST_U),
         "J": ("N", "O", FIRST_Q, LAST_U)}
memory = {"D": [AFTER], "E": ["improved_questions_gpu"], "F": ["first_unseen_questions_gpu"], "G": ["improved_unseen_questions_gpu"],
          "H": [AFTER, "first_unseen_questions_gpu"], "I": ["improved_questions_gpu", "improved_unseen_questions_gpu"],
          "J": ["improved_questions_cpu", "improved_unseen_questions_cpu"]}
for n, (name, fmt, formula) in enumerate(
        [("Fully correct", "0", '=COUNTIF({m},"Correct")'), ("Fully correct (share)", "0%", '=COUNTIF({m},"Correct")/COUNTA({m})'),
         ("Partly correct", "0", '=COUNTIF({m},"Partly correct")'), ("Made something up", "0", '=COUNTIF({m},"Made up")'),
         ("Made something up (share)", "0%", '=COUNTIF({m},"Made up")/COUNTA({m})'),
         ("Average response time (seconds)", "0.0", "=AVERAGE({s})"), ("Slowest response (seconds)", "0.0", "=MAX({s})")], 5):
    put(new, f"C{n}", name).border = line
    for letter, (m, s, a, z) in areas.items():
        put(new, f"{letter}{n}", formula.format(m=f"${m}${a}:${m}${z}", s=f"${s}${a}:${s}${z}"), fmt=fmt, across="right",
            bold=letter in "EGI").border = line
put(new, "C12", "Peak memory, RAM (GB)").border = line
for letter, names in memory.items():
    put(new, f"{letter}12", max(results[x]["summary"]["peak_ram_mb"] for x in names) / 1000, color="0000FF", fmt="0.0", across="right").border = line

put(new, "A14", "What was added", bold=True, size=12, wrap=False)
for n, text in enumerate([
    "1. Fact cards. Ordinary code reads the credit, semester and grade tables, compares pages, and notes conflicts. The model gets these facts as clear sentences.",
    "2. Labels. Every passage now says which course and semester it belongs to.",
    "3. Second look. The model must say what the question asks for and what the quoted line is about. If they differ, the answer is held back.",
    '="Code alone, without the model, answered "&COUNTIF($I$%d:$I$%d,"Code")&" of the 45 questions: the ones asking if the document agrees with itself."' % (FIRST_Q, LAST_U)], 15):
    put(new, f"A{n}", text, wrap=False)
put(new, "A20", "What is still wrong", bold=True, size=12, wrap=False)
put(new, "A21", "H02, H03 and H04 were right or partly right before and are now wrong. The model still slips when it must compare two percentages or keep two similar lists apart.", wrap=False)
put(new, "A22", "The unseen questions are the fairer test, because the fixes came from failures in the original 25. They have the same style and author though, so expect a lower score on real student questions.", wrap=False)

header(new, FIRST_Q - 1, ["ID", "Type", "Question", "Correct answer", "First version answer", "Mark first", "Improved answer", "Mark improved",
                          "Answered by", "What changed", "Seconds first", "Seconds improved", "Answer on CPU only", "Mark CPU", "Seconds CPU"])
sets = [(questions, AFTER, "improved_questions_gpu", "improved_questions_cpu"),
        (unseen, "first_unseen_questions_gpu", "improved_unseen_questions_gpu", "improved_unseen_questions_cpu")]
every_mark = {**MARKS, **ROUND_2}
n = FIRST_Q
for asked, first, better, cpu in sets:
    for q in asked:
        f, b, c = (rows[name][q["id"]] for name in (first, better, cpu))
        by = "Code" if b["by_code"] else "Held back by second look" if b["withdrawn"] else "Model"
        values = [q["id"], TYPES[q["type"]], q["question"], q["expected"].replace("NOT IN DOCUMENT", "Not in the document"),
                  f["answer"], WORDS[every_mark[first][q["id"]]], b["answer"], WORDS[every_mark[better][q["id"]]], by,
                  ROUND_2_NOTES.get(q["id"]), f["seconds"], b["seconds"], c["answer"], WORDS[every_mark[cpu][q["id"]]], c["seconds"]]
        for i, value in enumerate(values, 1):
            number = i in (11, 12, 15)
            put(new, f"{col(i)}{n}", value, fmt="0.0" if number else None, across="right" if number else "left").border = line
        n += 1
widths(new, [6, 11, 36, 30, 36, 13, 38, 13, 13, 38, 9, 10, 36, 13, 9])
for letter in "FHN":
    colour_marks(new, f"{letter}{FIRST_Q}:{letter}{LAST_U}")
landscape(new)
put(top, "A4", "=\"Round 2 (next sheet) fixed most failures. On 20 unseen questions: \"&'Improved version'!F5&\" correct before the fixes, \"&'Improved version'!G5&\" after.\"", bold=True, color="1F3A68", wrap=False)

book.save(HERE / "evaluation_sheet.xlsx")
print("Saved", HERE / "evaluation_sheet.xlsx")
