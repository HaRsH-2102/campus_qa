"""Turns the curriculum's tables into short "fact cards", using ordinary code and no AI.

A small model misreads tables and does not notice when two pages disagree. Code can do both reliably.
Each card lists what every page says about one course, category or semester, and says if the pages disagree.
"""
import re
from collections import defaultdict
from dataclasses import replace

from .document import Passage
from .search import KeywordSearch, words

CODE = r"(?:[A-Z]{2,4}\s?-?\d{3}|HSMC\s*\(H-102\))"
SEMESTER = r"(?:VIII|VII|VI|IV|V|III|II|I)"
NOT_CONSISTENT = "The document is NOT consistent: "
ORDER = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]

# "2 HS104 Design Thinking 0 0 2 II 1"      number, code, title, L T P, semester, credits
TABLE_ROW = re.compile(rf"^\d+ ({CODE}) (.+?) [\d-] [\d-] [\d-] ({SEMESTER}) (\d+\.?\d*)$")
# "5 PC208 Machine Learning 3 3 0 0 3"      number, code, title, hours, credits
PLAN_ROW = re.compile(rf"^\d+ ({CODE}) (.+?) (?:[\d-]\^? ){{3,4}}(\d+\.?\d*)$")
COURSE_PAGE = re.compile(r"Course Code\s*:\s*(\S.*?)\n\s*Course Title\s*:\s*(.+?)\n\s*Number of Credits\s*:\s*(\d+\.?\d*)", re.S)
CATEGORIES = ["Humanities", "Basic Science", "Engineering Science", "Program Core", "Professional Elective",
              "Open Elective", "Project Work", "Audit"]


def tidy(text):
    return re.sub(r"\s+", " ", text).strip()


def rows(lines, pattern):
    """Table rows can be broken over several lines, so lines are joined until the row is complete."""
    waiting = ""
    for line in lines:
        starts = re.match(rf"\d+ +{CODE}", line)
        waiting = line if starts else f"{waiting} {line}" if waiting else ""
        found = pattern.match(tidy(waiting))
        if found:
            yield found.groups()
            waiting = ""


def collect(pages):
    """pages: {page number: text}. Returns facts about courses, categories, semesters and grades."""
    courses, names = defaultdict(list), {}   # code -> [(page, semester or None, credits)]
    categories = defaultdict(list)           # category -> [(page, credits, where)]
    semesters, grades, category = {}, [], None
    for page, text in pages.items():
        lines = [tidy(line) for line in text.splitlines()]
        for code, title, semester, credits in rows(lines, TABLE_ROW):
            code = code.replace(" ", "")
            names.setdefault(code, title)
            courses[code].append((page, semester, float(credits)))

        # the semester plan: a "SEMESTER IV" heading, its courses, then a TOTAL line
        for block in re.split(r"\n(?=SEMESTER )", "\n" + "\n".join(lines))[1:]:
            semester, block = block.split(maxsplit=2)[1], block.splitlines()
            total = [line for line in block if line.startswith("TOTAL ")]
            if semester in ORDER and total:
                semesters[semester] = (page, float(total[0].split()[-1]))
                for code, title, credits in rows(block, PLAN_ROW):
                    code = code.replace(" ", "")
                    names.setdefault(code, title)
                    courses[code].append((page, semester, float(credits)))

        for code, title, credits in COURSE_PAGE.findall(text):
            code = re.sub(r"[\s-]", "", code)
            if code != "XXNNN":  # electives have no code of their own
                names.setdefault(code, tidy(title))
                courses[code].append((page, None, float(credits)))

        # category credits: the overview table, the "(ii) Credits" line and the "Total Credits" line
        whole = tidy(text)
        for name in CATEGORIES:
            overview = re.search(rf"\d\. {name}[^\d]*?Courses[^\d]*? (\d+) |\d\. {name}[^\d]*? (\d+) ", whole, re.I)
            if "Breakup of Credits" in text and overview:
                categories[name].append((page, float(overview[1] or overview[2]), "overview table"))
        for line in lines:
            heading = [name for name in CATEGORIES if line.upper().startswith(name.upper()) and line.isupper() or
                       line.upper().startswith(name.upper()) and re.search(r"\[[A-Z]+\]$", line)]
            category = heading[0] if heading else category
            stated = re.match(r"\(ii\) Credits: (\d+)|Total Credits (\d+)", line)
            if stated and category:
                where = "line above the table" if stated[1] else "table total"
                categories[category].append((page, float(stated[1] or stated[2]), where))

        if "Assigned Grade" in text:
            grades = [(page, *found) for found in re.findall(r"(\d+-\d+|< \d+) ([A-Z]{2}/[A-Z]\+?)", whole)]
    return {"courses": courses, "names": names, "categories": categories, "semesters": semesters, "grades": grades}


def disagreements(statements):
    """statements: [(page, value)]. Returns "7 on page 19 and 27, but 7.5 on page 125", or "" if all agree."""
    pages = defaultdict(list)
    for page, value in statements:
        if value is not None and page not in pages[value]:
            pages[value].append(page)
    if len(pages) < 2:
        return ""
    return ", but ".join(f"{value} on page {' and '.join(map(str, p))}" for value, p in pages.items())


def number(value):
    return f"{value:g}"


def in_credits(value):
    return f"{value:g} credit" + ("" if value == 1 else "s")


def make_cards(pages):
    facts, cards = collect(pages), []

    def add(title, lines, where, conflict=None):
        first = [f"{NOT_CONSISTENT}{conflict}."] if conflict else []
        last = ["The document is consistent about this."] if conflict == "" else []
        cards.append(Passage(min(where), "", "\n".join([title, *first, *lines, *last]), title, sorted(set(where))))

    for code, said in facts["courses"].items():
        lines = [f"Page {page}: " + (f"Semester {semester}, " if semester else "") + in_credits(credits)
                 for page, semester, credits in said]
        problems = [f"{what}: {text}" for what, text in [
            ("semester", disagreements([(page, semester) for page, semester, _ in said])),
            ("credits", disagreements([(page, number(credits)) for page, _, credits in said]))] if text]
        add(f"Course {code} {facts['names'][code]}", lines, [s[0] for s in said], "; ".join(problems) if len(said) > 1 else None)

    for name, said in facts["categories"].items():
        add(f"{name} courses: total credits", [f"Page {page}, {where}: {in_credits(credits)}" for page, credits, where in said],
            [s[0] for s in said], disagreements([(page, number(credits)) for page, credits, _ in said]))

    totals = {s: facts["semesters"][s] for s in ORDER if s in facts["semesters"]}
    if totals:
        by_size = sorted(totals, key=lambda s: totals[s][1])
        add("Total credits of each semester", [f"Semester {s}: {in_credits(credits)} (page {page})" for s, (page, credits) in totals.items()]
            + [f"Highest: Semester {by_size[-1]}. Lowest: Semester {by_size[0]}. All semesters together: {number(sum(c for _, c in totals.values()))} credits."],
            [page for page, _ in totals.values()])
    if facts["grades"]:
        add("Grade for each range of marks", [f"{marks.replace('-', ' to ').replace('< ', 'below ')} marks: grade {grade}"
                                             for _, marks, grade in facts["grades"]], [g[0] for g in facts["grades"]])
    return cards


def look_up_number(card, question):
    """Finds the row for a number in the question, such as 57 in "51 to 60 marks", so the model need not compare."""
    extra = []
    for asked in re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.]*\d|\s*%)", question):
        for line in card.text.splitlines():
            row = re.match(r"(\d+) to (\d+) marks: |below (\d+) marks: ", line)
            if row and (float(row[1]) <= float(asked) <= float(row[2]) if row[1] else float(asked) < float(row[3])):
                extra.append(f"{asked} marks is in this row: {line}")
    return replace(card, text="\n".join([card.text, *extra])) if extra else card


class CardSearch:
    """A course card is used only when the question names that course. Two summary cards are always added."""

    def __init__(self, cards):
        self.courses = [(card, words(card.label.split()[1]), set(words(card.label.split(maxsplit=2)[2])) - {"introduction"})
                        for card in cards if card.label.startswith("Course ")]
        self.summaries = [card for card in cards if not card.label.startswith("Course ")]
        self.search = KeywordSearch([f"{card.label} {card.label} {card.text}" for card in self.summaries])

    def find(self, question, most=2):
        asked = set(words(question))
        named = [(set(code) <= asked, len(title), card) for card, code, title in self.courses
                 if set(code) <= asked or title <= asked]
        named.sort(key=lambda item: item[:2], reverse=True)  # a matching code first, then the longest title
        summaries = [self.summaries[i] for i in self.search.rank(question)[:2]]
        named = [card for _, _, card in named[:most]]
        self.about = named + [card for card in summaries if set(words(card.label.split(" courses:")[0])) <= asked]
        return named + [look_up_number(card, question) for card in summaries]


def conflict(card):
    """The conflict on a card, such as "credits: 7 on page 19 and 27, but 7.5 on page 125", or ""."""
    line = card.text.splitlines()[1]
    return line[len(NOT_CONSISTENT):].rstrip(".") if line.startswith(NOT_CONSISTENT) else ""
