"""Reads the PDF and cuts it into short passages that remember their page."""
import re
from dataclasses import dataclass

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


def read_passages(pdf_path):
    passages = []
    for page_number, page in enumerate(PdfReader(pdf_path).pages, start=1):
        text = PAGE_HEADER.sub("", page.extract_text() or "")
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
        lines = [line for line in lines if line]
        printed = lines.pop(0) if lines and lines[0].isdigit() else ""
        if printed != str(page_number - 1):  # the cover starts with the year, not a page number
            printed = ""
        text = "\n".join(lines)
        if len(text) < 60:  # blank pages and chapter dividers
            continue
        for start in range(0, len(text), PASSAGE_SIZE - OVERLAP):
            passages.append(Passage(page_number, printed, text[start:start + PASSAGE_SIZE]))
            if start + PASSAGE_SIZE >= len(text):
                break
    return passages
