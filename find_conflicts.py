"""Lists every place where the curriculum disagrees with itself: python find_conflicts.py

No AI is used here. Code reads the tables and compares what each page says about the same course or category.
"""
from assistant.document import read_pages
from assistant.facts import collect, conflict, make_cards
from assistant.qa import DOCUMENT

if __name__ == "__main__":
    pages = {page: text for page, (_, text) in read_pages(DOCUMENT).items()}
    found = [(card.label.removeprefix("Course "), conflict(card)) for card in make_cards(pages) if conflict(card)]
    print(f"{len(found)} facts that differ between pages:")
    for name, difference in found:
        print(f"  {name}: {difference}")

    facts = collect(pages)
    only_on_course_page = [(code, said[0][0]) for code, said in facts["courses"].items()
                           if all(semester is None for _, semester, _ in said)]
    print(f"\n{len(only_on_course_page)} course codes that no table contains:")
    for code, page in only_on_course_page:
        print(f"  {code} {facts['names'][code]} (page {page})")
