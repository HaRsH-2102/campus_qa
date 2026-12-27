"""Runs the 25 questions and saves raw results.

python eval/evaluate.py --prompt cite_first       the "before" run
python eval/evaluate.py --prompt quote_first      the "after" run (only the prompt changes)
add --search hybrid to try the second search method
add --cpu to measure a laptop without a graphics card
add --practice to use the 7 practice questions instead of the 25 test questions
"""
import argparse
import json
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from assistant.qa import Assistant  # noqa: E402


def check(question, result):
    """A first automatic mark. Every answer is then read against the PDF by a reviewer."""
    if question["type"] == "not_in_doc":
        return result["refused"]
    text = result["answer"].lower()
    return not result["refused"] and all(any(w.lower() in text for w in group) for group in question["must"])


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    options.add_argument("--search", choices=["keyword", "meaning", "hybrid"], default="keyword")
    options.add_argument("--prompt", choices=["cite_first", "quote_first"], default="quote_first")
    options.add_argument("--version", choices=["first", "improved"], default="improved")
    options.add_argument("--questions", choices=["questions", "unseen_questions", "practice_questions"], default="questions")
    options.add_argument("--cpu", action="store_true")
    options.add_argument("--only", help="comma separated question ids")
    options = options.parse_args()

    questions = json.loads((ROOT / "eval" / f"{options.questions}.json").read_text(encoding="utf-8"))
    if options.only:
        questions = [q for q in questions if q["id"] in options.only.split(",")]
    started = time.time()
    assistant = Assistant(search=options.search, prompt=options.prompt, improved=options.version == "improved",
                          cpu_only=options.cpu)
    startup = time.time() - started
    assistant.ask("What is this document about?")  # warm up, not counted

    rows = []
    for q in questions:
        r = assistant.ask(q["question"])
        found = [page for p in r["passages"] for page in p["pages"]]
        row = {**q, "answer": r["answer"], "quotes": r["quotes"], "refused": r["refused"], "seconds": r["seconds"],
               "pages_found": found, "pages_cited": [page for p in r["passages"] if p["cited"] for page in p["pages"]], "withdrawn": r["withdrawn"], "by_code": r["by_code"], "second_look": r["second_look"],
               "right_page_found": bool(set(found) & set(q["pages"])) if q["pages"] else None,
               "auto_mark": check(q, r)}
        rows.append(row)
        print(f"{q['id']} {'ok ' if row['auto_mark'] else 'BAD'} {r['seconds']:5.1f}s pages {found}  {r['answer'][:230]!r} quotes {[(q['number'], q['words'][:70], q['verified']) for q in r['quotes']]} {r['second_look']!r}", flush=True)

    device = "cpu" if options.cpu else "gpu"
    summary = {"search": options.search, "prompt": options.prompt, "device": device, "machine": platform.processor(),
               "startup_seconds": round(startup, 1),
               "average_seconds": round(sum(r["seconds"] for r in rows) / len(rows), 2),
               "slowest_seconds": max(r["seconds"] for r in rows),
               "peak_ram_mb": round(assistant.memory_mb()),
               "auto_correct": sum(r["auto_mark"] for r in rows), "questions": len(rows)}
    print(json.dumps(summary, indent=1))
    if not options.only and options.questions != "practice_questions":
        target = ROOT / "eval" / (f"results_{options.search}_{options.prompt}_{device}.json" if options.version == "first" and options.questions == "questions"
                                  else f"results_{options.version}_{options.questions}_{device}.json")
        target.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1, ensure_ascii=False), encoding="utf-8")
