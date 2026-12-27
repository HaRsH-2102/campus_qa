"""Reads the PDF and cuts it into short passages that remember their page."""
import re
from dataclasses import dataclass, field

from pypdf import PdfReader

PASSAGE_SIZE = 1100  # characters, about 250 to 300 tokens
OVERLAP = 200        # repeated at the start of the next passage, so no sentence is lost at a cut

PAGE_HEADER = re.compile(
    r"AICTE\s+Model\s+Curriculum\s+for\s+UG\s+Degree\s+Course\s+in\s+Computer\s+Science\s+and\s+"
    r"Engineering\s*\(Artificial\s+Intelligence\s+and\s+Data\s+Science\s*\(AI&DS\)\)\s*", re.I)


@dataclass
class Passage:
    page: int     # page number shown by a PDF viewer
    printed: str  # page number printed on the paper itself (one less in this PDF)
    text: str
    label: str = ""                             # the course this text belongs to, if any
    pages: list = field(default_factory=list)   # fact cards draw on several pages


def read_pages(pdf_path):
    """Returns {page number: (printed page number, text)} without the header that repeats on every page."""
    pages = {}
    for page_number, page in enumerate(PdfReader(pdf_path).pages, start=1):
        text = PAGE_HEADER.sub("", page.extract_text() or "")
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
        lines = [line for line in lines if line]
        printed = lines.pop(0) if lines and lines[0].isdigit() else ""
        if printed != str(page_number - 1):  # the cover starts with the year, not a page number
            printed = ""
        pages[page_number] = (printed, "\n".join(lines))
    return pages


def cut(text):
    """Cuts a text into overlapping pieces."""
    for start in range(0, len(text), PASSAGE_SIZE - OVERLAP):
        yield text[start:start + PASSAGE_SIZE]
        if start + PASSAGE_SIZE >= len(text):
            break


def read_passages(pdf_path):
    """First version: pieces of plain text that know only their page."""
    return [Passage(page, printed, piece) for page, (printed, text) in read_pages(pdf_path).items()
            if len(text) >= 60 for piece in cut(text)]  # shorter pages are blank or chapter dividers


def read_labelled_passages(pages):
    """Improved version: starts a new piece at every course, and labels each piece with its course and semester."""
    passages, label, semester = [], "", ""
    for page, (printed, text) in pages.items():
        if text.startswith("Appendix"):
            label = semester = ""
        for section in re.split(r"\n(?=SEMESTER [IV]+\n|Course Code\s*:)", text):
            heading = re.match(r"SEMESTER ([IV]+)$", section.split("\n")[0])
            if heading:
                semester, label = heading[1], ""
            course = re.search(r"Course Code\s*:\s*(.+?)\nCourse Title\s*:\s*(.+?)\nNumber of Credits", section, re.S)
            if course:
                code, title = (re.sub(r"\s+", " ", part).strip() for part in course.groups())
                label = f"Course {code} {title}".replace("XXNNN ", "") + (f", Semester {semester}" if semester else "")
            if len(section) >= 60:
                passages += [Passage(page, printed, piece, label) for piece in cut(section)]
    return passages
