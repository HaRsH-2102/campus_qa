"""Runs the 25 questions and saves raw results.

python eval/evaluate.py --search keyword          the "before" run
python eval/evaluate.py --search hybrid           the "after" run
add --cpu to measure a laptop without a graphics card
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
    options.add_argument("--search", choices=["keyword", "meaning", "hybrid"], default="hybrid")
    options.add_argument("--cpu", action="store_true")
    options.add_argument("--only", help="comma separated question ids")
    options = options.parse_args()

    questions = json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
    if options.only:
        questions = [q for q in questions if q["id"] in options.only.split(",")]
    started = time.time()
    assistant = Assistant(search=options.search, cpu_only=options.cpu)
    startup = time.time() - started
    assistant.ask("What is this document about?")  # warm up, not counted

    rows = []
    for q in questions:
        r = assistant.ask(q["question"])
        found = [p["page"] for p in r["passages"]]
        row = {**q, "answer": r["answer"], "refused": r["refused"], "seconds": r["seconds"],
               "pages_found": found, "pages_cited": [p["page"] for p in r["passages"] if p["cited"]],
               "right_page_found": bool(set(found) & set(q["pages"])) if q["pages"] else None,
               "auto_mark": check(q, r)}
        rows.append(row)
        print(f"{q['id']} {'ok ' if row['auto_mark'] else 'BAD'} {r['seconds']:5.1f}s pages {found}  {r['answer'][:230]!r}", flush=True)

    device = "cpu" if options.cpu else "gpu"
    summary = {"search": options.search, "device": device, "machine": platform.processor(),
               "startup_seconds": round(startup, 1),
               "average_seconds": round(sum(r["seconds"] for r in rows) / len(rows), 2),
               "slowest_seconds": max(r["seconds"] for r in rows),
               "peak_ram_mb": round(assistant.memory_mb()),
               "auto_correct": sum(r["auto_mark"] for r in rows), "questions": len(rows)}
    print(json.dumps(summary, indent=1))
    if not options.only:
        target = ROOT / "eval" / f"results_{options.search}_{device}.json"
        target.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1, ensure_ascii=False), encoding="utf-8")
