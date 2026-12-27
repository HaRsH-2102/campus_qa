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
sheet = book.create_sheet("Round 1, all 25")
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
put(extra, "A1", "Two more round 1 runs with the after version. Neither is used on the Summary sheet.", bold=True, size=12, wrap=False)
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
put(extra, "B31", "Fully correct (of 25)", bold=True)
put(extra, "B32", "Made something up", bold=True)
put(extra, "B33", "Average seconds", bold=True)
put(extra, "B34", "Peak memory, RAM (GB)", bold=True)
for mark, seconds, name in (("D", "E", HYBRID), ("G", "H", CPU)):
    put(extra, f"{mark}31", f'=COUNTIF({mark}5:{mark}29,"Correct")', bold=True)
    put(extra, f"{mark}32", f'=COUNTIF({mark}5:{mark}29,"Made up")', bold=True)
    put(extra, f"{mark}33", f"=AVERAGE({seconds}5:{seconds}29)", bold=True, fmt="0.0")
    put(extra, f"{mark}34", results[name]["summary"]["peak_ram_mb"] / 1000, bold=True, color="0000FF", fmt="0.0")
extra.freeze_panes = "C5"
landscape(extra)

# Sheet 1: the summary, calculated from the other sheets
top = book.active
top.title = "Summary"
put(top, "A1", "Campus Desk evaluation", bold=True, size=15, wrap=False)
put(top, "A2", "Document: AICTE Model Curriculum, B.Tech AI and Data Science (157 pages). Model: IBM Granite 4.0 Micro, "
               "3.4 billion parameters, running on the laptop.", wrap=False)
put(top, "A3", "Round 1 is the one change the assignment asks for: the model must copy the line it relies on before it answers.", wrap=False)
put(top, "A4", "Round 2 fixes the causes of the failures. It is the final version, and it was also tested on 20 new questions that neither version had seen.", wrap=False)

R1, R2 = "'Round 1, all 25'!", "'Round 2, all 45'!"
FIRST_Q, LAST_Q, FIRST_U, LAST_U = 26, 50, 51, 70  # rows on the round 2 sheet: the original 25, then the 20 new ones


def area(sheet_name, column, first, last):
    return f"{sheet_name}${column}${first}:${column}${last}"


# column on this sheet: (types, marks, seconds)
columns = {"B": (area(R1, "B", 2, 26), area(R1, "G", 2, 26), area(R1, "M", 2, 26)),
           "C": (area(R1, "B", 2, 26), area(R1, "I", 2, 26), area(R1, "N", 2, 26)),
           "E": (area(R2, "B", FIRST_Q, LAST_Q), area(R2, "H", FIRST_Q, LAST_Q), area(R2, "L", FIRST_Q, LAST_Q)),
           "F": (area(R2, "B", FIRST_U, LAST_U), area(R2, "F", FIRST_U, LAST_U), area(R2, "K", FIRST_U, LAST_U)),
           "G": (area(R2, "B", FIRST_U, LAST_U), area(R2, "H", FIRST_U, LAST_U), area(R2, "L", FIRST_U, LAST_U))}
memory = {"B": BEFORE, "C": AFTER, "E": "improved_questions_gpu", "F": "first_unseen_questions_gpu", "G": "improved_unseen_questions_gpu"}
header(top, 6, ["Measure", "Round 1: before", "Round 1: after one change", "Change in round 1", "Round 2: final version, same 25",
                "20 new questions: round 1 version", "20 new questions: final version"])
for letter in "BCDEFG":
    top[f"{letter}6"].alignment = Alignment(horizontal="right", vertical="top", wrap_text=True)
table = [("Accuracy (fully correct)", "0%", '=COUNTIF({m},"Correct")/COUNTA({m})'),
         ("Fully correct (count)", "0", '=COUNTIF({m},"Correct")'),
         ("   Easy questions correct", "0", '=COUNTIFS({k},"Easy",{m},"Correct")'),
         ("   Hard questions correct", "0", '=COUNTIFS({k},"Hard",{m},"Correct")'),
         ("   Not in document, correctly refused", "0", '=COUNTIFS({k},"Not in document",{m},"Correct")'),
         ("Partly correct", "0", '=COUNTIF({m},"Partly correct")'),
         ("No usable answer", "0", '=COUNTIF({m},"No answer")'),
         ("Made something up (count)", "0", '=COUNTIF({m},"Made up")'),
         ("Made something up (share)", "0%", '=COUNTIF({m},"Made up")/COUNTA({m})'),
         ("Average response time (seconds)", "0.0", "=AVERAGE({s})"),
         ("Slowest response (seconds)", "0.0", "=MAX({s})")]
for n, (name, fmt, formula) in enumerate(table, 7):
    put(top, f"A{n}", name, bold=n in (7, 15)).border = line
    for letter, (k, m, s) in columns.items():
        put(top, f"{letter}{n}", formula.format(k=k, m=m, s=s), bold=letter in "EG", fmt=fmt, across="right",
            fill="E4EDFB" if letter in "EG" else None).border = line
    share = fmt == "0%"
    put(top, f"D{n}", f"=(C{n}-B{n})*100" if share else f"=C{n}-B{n}",
        fmt='+0" points";-0" points";0' if share else f"+{fmt};-{fmt};0", across="right").border = line
put(top, "A18", "Peak memory, RAM (GB)").border = line
for letter, name in memory.items():
    put(top, f"{letter}18", results[name]["summary"]["peak_ram_mb"] / 1000, color="0000FF", bold=letter in "EG", fmt="0.0",
        across="right", fill="E4EDFB" if letter in "EG" else None).border = line
put(top, "D18", "=C18-B18", fmt="+0.0;-0.0;0", across="right").border = line
put(top, "A19", "Easy, hard and not in document: 10, 10 and 5 questions in the original set; 8, 7 and 5 in the new set.", size=9, color="5B6780", wrap=False)

put(top, "A21", "What the numbers say", bold=True, size=12)
all_marks, cpu_marks, cpu_seconds = area(R2, "H", FIRST_Q, LAST_U), area(R2, "N", FIRST_Q, LAST_U), area(R2, "O", FIRST_Q, LAST_U)
says = [
    '="Round 1 raised accuracy from "&TEXT(B7,"0%")&" to "&TEXT(C7,"0%")&", but made up answers also went from "&B14&" to "&C14&"."',
    '="Round 2 cut made up answers on the same 25 from "&C14&" to "&E14&", and accuracy reached "&TEXT(E7,"0%")&"."',
    '="On 20 new questions the final version got "&G8&" right. The round 1 version got "&F8&". This is the fairest comparison, because the fixes came from failures in the original 25."',
    f'="Over all 45 questions the final version got "&COUNTIF({all_marks},"Correct")&" fully right and made up "&COUNTIF({all_marks},"Made up")&". The questions share one style and author, so expect less on real student questions."',
    f'="Without a graphics card the final version got "&COUNTIF({cpu_marks},"Correct")&" of 45 right, at "&TEXT(AVERAGE({cpu_seconds}),"0")&" seconds per answer."',
]
for n, text in enumerate(says, 22):
    top.merge_cells(f"A{n}:G{n}")
    put(top, f"A{n}", text)
    top.row_dimensions[n].height = 29 if n in (24, 25) else 16

put(top, "A28", "Three worst failures of round 1, and what fixed them", bold=True, size=12, wrap=False)
header(top, 29, ["Failure", "What it said", "", "What is true", "", "Fix added in round 2", "Now"])
for row, texts in enumerate([
    ("N04, attendance rule. Worst, because it cited a real page and passed the quote check.",
     "At least 40% attendance is needed to avoid the FR grade.",
     "The document gives no attendance percentage. 40% is the pass mark.",
     "A second look asks if the quoted line is about the thing asked.", "Fixed. The answer is held back."),
    ("H05 and H06, conflicts inside the document.",
     "Design Thinking is in Semester II and Project II is 7 credits. The document is consistent.",
     "Design Thinking is also listed in Semester I (page 25). Project II is also 7.5 credits (page 125).",
     "Code reads the tables and compares what each page says.", "Fixed. It names the pages that differ."),
    ("H07, comparing semester totals.",
     "Highest is Semester IV with 16 credits, lowest is Semester III with 5.5.",
     "Highest is Semester III with 27.5, lowest is Semester VIII with 16.",
     "Code reads the totals and gives them to the model as clear sentences.", "Fixed.")], 30):
    for letter, end, text in zip("ABDFG", "ACEFG", texts):
        if letter != end:
            top.merge_cells(f"{letter}{row}:{end}{row}")
        put(top, f"{letter}{row}", text)
    for letter in "ABCDEFG":
        top[f"{letter}{row}"].border = line
    top.row_dimensions[row].height = 45

put(top, "A34", "What is still wrong in the final version, and what I would fix next", bold=True, size=12, wrap=False)
header(top, 35, ["Failure", "What it said", "", "What is true", "", "Next fix", ""])
for row, texts in enumerate([
    ("H02, pass or fail. Worse than in round 1.", "Yes, the student passes with 35% in the final exam.",
     "No. Each part needs at least 40%.", "Let code compare the percentages. Worded slightly differently, the model gets it right, so it is fragile."),
    ("H03, choices for Professional Elective III. Worse than in round 1.", "It added the four choices of Professional Elective IV.",
     "Only three: computer vision, natural language or speech processing.", "Cut that page into one passage for each elective, and show only the one asked about."),
    ("H04, internship credits. Worse than in round 1.", "Both internships carry 1.5 credits.",
     "The first carries 1.5 and the second 3, so 4.5 together.", "Let code add up credits when a question names two courses.")], 36):
    for letter, end, text in zip("ABDF", "ACEG", texts):
        if letter != end:
            top.merge_cells(f"{letter}{row}:{end}{row}")
        put(top, f"{letter}{row}", text)
    for letter in "ABCDEFG":
        top[f"{letter}{row}"].border = line
    top.row_dimensions[row].height = 32

put(top, "A40", "How it was measured", bold=True, size=12)
how = ["Each set of questions, with its answers, was saved before the version it tests was run. Changes were tried on separate practice questions (7 in round 1, 19 in round 2), never on the 20 new ones.",
       "Claude (AI) drafted the questions and gave the first marks by comparing each answer with the PDF page. Correct means fully correct. Made up means stated as fact when the document says otherwise, which includes misread tables.",
       "45 questions is a small test. Run it again with eval/evaluate.py. Two more round 1 runs, with a second search model and without a graphics card, are on the last sheet.",
       "Laptop: Intel i7-14650HX, 16 GB RAM, NVIDIA RTX 4060 8 GB, Windows 11, plugged in. On battery round 1 was about 3 times slower. Memory is main memory (RAM) of the model process, not graphics card memory. Blue figures were measured by the test script and typed in."]
for n, text in enumerate(how, 41):
    top.merge_cells(f"A{n}:G{n}")
    put(top, f"A{n}", text)
    top.row_dimensions[n].height = 29
widths(top, [40, 17, 19, 17, 21, 25, 25])
landscape(top)

# Sheet 2: round 2, after fixing the causes of the failures
new = book.create_sheet("Round 2, all 45", 1)
unseen = json.loads((HERE / "unseen_questions.json").read_text(encoding="utf-8"))
put(new, "A1", "Round 2: fixing the causes, then testing on questions neither version had seen", bold=True, size=15, wrap=False)
put(new, "A2", "First version = the round 1 version after the one change. The 20 new questions were saved before the improved version was written, and it was tested on them once.", wrap=False)
assert (LAST_Q - FIRST_Q + 1, LAST_U - FIRST_U + 1) == (len(questions), len(unseen))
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

book.save(HERE / "evaluation_sheet.xlsx")
print("Saved", HERE / "evaluation_sheet.xlsx")
