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
PLAN_ROW = re.compile(rf"^\d+ ({CODE}|XXNNN) (.+?) (?:[\d-]\^? ){{3,4}}(\d+\.?\d*)$")
COURSE_PAGE = re.compile(r"Course Code\s*:\s*(\S.*?)\n\s*Course Title\s*:\s*(.+?)\n\s*Number of Credits\s*:\s*(\d+\.?\d*)", re.S)
CATEGORIES = ["Humanities", "Basic Science", "Engineering Science", "Program Core", "Professional Elective",
              "Open Elective", "Project Work", "Audit"]


def tidy(text):
    return re.sub(r"\s+", " ", text).strip()


def rows(lines, pattern):
    """Table rows can be broken over several lines, so lines are joined until the row is complete."""
    waiting = ""
    for line in lines:
        starts = re.match(rf"\d+ +(?:{CODE}|XXNNN)", line)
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
    plan, electives, pass_rule = defaultdict(list), [], None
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
                    plan[semester].append((page, code, title, float(credits)))
                    if code != "XXNNN":  # electives have no code of their own
                        names.setdefault(code, title)
                        courses[code].append((page, semester, float(credits)))

        for code, title, credits in COURSE_PAGE.findall(text):
            code = re.sub(r"[\s-]", "", code)
            if code != "XXNNN":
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
        if "elective are listed" in whole:
            electives = [(page, tidy(name)) for name in re.findall(r"^\d+\. (.+)$", text, re.M)]
        rule = re.search(r"The student has to obtain at least (\d+)% marks individually both in internal assessment and "
                         r"end semester exams to pass", whole)
        if rule:
            pass_rule = (page, rule[0], float(rule[1]))
    return {"plan": plan, "electives": electives, "pass_rule": pass_rule, "courses": courses, "names": names, "categories": categories, "semesters": semesters, "grades": grades}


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
    for semester, courses in facts["plan"].items():
        lines = [f"{n}. {title}" + ("" if code == "XXNNN" else f" ({code})") + f", {in_credits(credits)}"
                 for n, (_, code, title, credits) in enumerate(courses, 1)]
        add(f"Courses in Semester {semester}", [f"Semester {semester} has {len(courses)} courses:", *lines], [c[0] for c in courses])
    if facts["electives"]:
        add("Professional electives a student can choose from", [f"{n}. {name}" for n, (_, name) in enumerate(facts["electives"], 1)],
            [e[0] for e in facts["electives"]])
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


def plain_question(question):
    """People write "sem 3" or "project 2". The document writes "Semester III" and "Project II"."""
    question = re.sub(r"\b([1-8])(?:st|nd|rd|th) sem(?:ester)?\b", r"semester \1", question, flags=re.I)
    question = re.sub(r"\bsem\b", "semester", question, flags=re.I)
    names = "semester|project|elective|internship|mathematics|maths|physics|chemistry"
    return re.sub(rf"\b({names})[\s-]*([1-8])\b", lambda m: f"{m[1]} {ORDER[int(m[2]) - 1]}", question, flags=re.I)


# Words that carry no special request. If nothing else is left in a question, code can answer it completely.
FILLER = set("""what which list show me tell name all every subject course paper semester in there taught offered have has how many
i can choose pick take available option study student are is my give total credit carry together combined sum add up worth do does
and of for the number much get if""".split())


def stems(text):
    """Words without a plural s, so "electives" matches "elective"."""
    return {w.rstrip("s") if len(w) > 3 else w for w in words(text)}


def pass_check(question, rule):
    """Compares marks with the pass rule. Returns (card, answer); the answer is "" if a mark is missing or unclear."""
    marks = [float(m) for m in re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?!\w|\.\d)", question) if float(m) <= 100]
    internal = re.search(r"internal", question, re.I)
    final = re.search(r"final|end semester|exam", question, re.I)
    if not rule or not marks or not re.search(r"\bpass|\bfail|\bclear", question, re.I) or not (internal or final):
        return None, ""
    page, sentence, least = rule
    checks = [f"{number(m)}% is " + ("enough" if m >= least else f"below {number(least)}%") for m in marks]
    title, answer = "Pass check for the marks in this question", ""
    if internal and final and len(marks) == 2:
        answer = (f"Yes, the student passes. Each part needs at least {number(least)}%, and {checks[0]} and {checks[1]}."
                  if min(marks) >= least else
                  f"No, the student does not pass. Each part needs at least {number(least)}%, and "
                  + " and ".join(c for c, m in zip(checks, marks) if m < least) + ".")
    return Passage(page, "", "\n".join([title, sentence + ".", *checks]), title, [page]), answer


def add_up(cards):
    """Adds the credits of several courses or categories. Returns (card, answer)."""
    parts = [(re.sub(r"^Course \S+ |: total credits$", "", card.label),
              float(re.findall(r"(\d+\.?\d*) credit", card.text)[-1])) for card in cards]
    line = " + ".join(f"{name} ({number(c)})" for name, c in parts) + f" = {number(sum(c for _, c in parts))} credits"
    pages = sorted({page for card in cards for page in card.pages})
    return Passage(pages[0], "", f"Credits added together\n{line}", "Credits added together", pages), line + "."


class CardSearch:
    """Picks the fact cards for a question. If the cards settle it completely, self.answer holds (answer, card)."""

    def __init__(self, cards, pass_rule):
        self.pass_rule = pass_rule
        self.semesters = {c.label.split()[-1]: c for c in cards if c.label.startswith("Courses in Semester ")}
        self.electives = next((c for c in cards if c.label.startswith("Professional electives")), None)
        self.courses = [(c, stems(c.label.split()[1]), stems(c.label.split(maxsplit=2)[2]) - {"introduction"})
                        for c in cards if c.label.startswith("Course ")]
        self.categories = [(c, stems(c.label.split(" courses:")[0])) for c in cards if c.label.endswith("courses: total credits")]
        self.summaries = [c for c in cards if not c.label.startswith("Course")]
        self.search = KeywordSearch([f"{c.label} {c.label} {c.text}" for c in self.summaries])

    def find(self, question, most=2):
        asked, extra, self.answer = stems(question), [], None
        courses = [(code <= asked, len(title), card, code | title) for card, code, title in self.courses
                   if code <= asked or title <= asked]
        courses.sort(key=lambda item: item[:2], reverse=True)  # a matching code first, then the longest title
        named, naming = [c[2] for c in courses[:most]], [c[3] for c in courses[:most]]
        categories = [(card, name) for card, name in self.categories if name <= asked]
        self.about = named + [card for card, _ in categories]

        def settle(card, answer, *names):
            """The code's answer counts only if the question asks for nothing else."""
            extra.append(card)
            if answer and not asked - FILLER - {w.lower() for w in ORDER} - set().union(*names):
                self.answer = (answer, card)

        card, answer = pass_check(question, self.pass_rule)
        if card:
            extra.append(card)
            self.answer = (answer, card) if answer else None
        semesters = {s.upper() for s in re.findall(rf"\bsemester ({SEMESTER})\b", question, re.I)}
        if len(semesters) == 1 and not named:
            card = self.semesters[semesters.pop()]
            _, first, *courses_there = card.text.splitlines()
            names = [re.sub(r"^\d+\. | \([A-Z-]+\d+\)|, [\d.]+ credits?$", "", line) for line in courses_there]
            wants_list = asked & {"subject", "course", "paper"}
            settle(card, f"{first} {'; '.join(names)}." if wants_list else "")
        elif re.search(r"together|combined|\btotal|\bsum|\badd", question, re.I):
            if len(named) > 1:
                settle(*add_up(named), *naming)
            elif len(categories) > 1 and not named:
                settle(*add_up([card for card, _ in categories]), *[name for _, name in categories])
        elif self.electives and not named and "elective" in asked:
            names = [re.sub(r"^\d+\. ", "", line) for line in self.electives.text.splitlines()[1:]]
            settle(self.electives, f"The document suggests {len(names)} professional electives: {'; '.join(names)}.", {"elective", "professional"})

        shown = {id(card) for card in extra + named}
        summaries = [self.summaries[i] for i in self.search.rank(question)[:2] if id(self.summaries[i]) not in shown]
        return extra + named + [look_up_number(card, question) for card in summaries]


def load_cards(pages):
    return CardSearch(make_cards(pages), collect(pages)["pass_rule"])


def conflict(card):
    """The conflict on a card, such as "credits: 7 on page 19 and 27, but 7.5 on page 125", or ""."""
    line = card.text.splitlines()[1]
    return line[len(NOT_CONSISTENT):].rstrip(".") if line.startswith(NOT_CONSISTENT) else ""
