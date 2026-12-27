"""Puts it together: search the document, ask the model, return the answer with its pages."""
import re
import time
from pathlib import Path

from .document import read_passages
from .engine import ChatModel, EmbeddingModel
from .search import KeywordSearch, MeaningSearch, merge

DOCUMENT = Path(__file__).resolve().parent.parent / "data" / "aicte_btech_ai_ds.pdf"
NOT_FOUND = "This is not in the document."

RULES = f"""You answer questions about one document, using only the numbered passages given to you.
- Put the number of the passage you used in square brackets after each fact, like [2].
- Keep the answer to one to three short sentences.
- If two passages disagree, say so and give both versions.
- If the passages do not contain the answer, reply exactly: {NOT_FOUND}
- Never use outside knowledge and never guess a number, name or date."""


class Assistant:
    def __init__(self, search="hybrid", passages_shown=5, cpu_only=False):
        self.passages = read_passages(DOCUMENT)
        self.search, self.passages_shown = search, passages_shown
        texts = [p.text for p in self.passages]
        self.keyword = KeywordSearch(texts)
        self.embedder = None
        if search != "keyword":
            self.embedder = EmbeddingModel()
            self.meaning = MeaningSearch(self.embedder.embed(texts), self.embedder.embed)
        self.chat = ChatModel(cpu_only)

    def find(self, question):
        if self.search == "keyword":
            order = self.keyword.rank(question)
        elif self.search == "meaning":
            order = self.meaning.rank(question)
        else:
            order = merge([self.keyword.rank(question)[:30], self.meaning.rank(question)[:30]])
        return [self.passages[i] for i in order[:self.passages_shown]]

    def ask(self, question):
        started = time.perf_counter()
        found = self.find(question)
        listing = "\n\n".join(f"[{n}] (page {p.page})\n{p.text}" for n, p in enumerate(found, 1))
        answer = self.chat.reply(RULES, f"Passages:\n{listing}\n\nQuestion: {question}")
        refused = NOT_FOUND.lower().rstrip(".") in answer.lower()
        cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer) if 1 <= int(n) <= len(found)})
        return {
            "question": question, "answer": answer, "refused": refused,
            "seconds": round(time.perf_counter() - started, 2),
            "passages": [{"number": n, "page": p.page, "printed": p.printed, "text": p.text,
                          "cited": n in cited} for n, p in enumerate(found, 1)],
        }

    def memory_mb(self):
        return self.chat.memory_mb() + (self.embedder.memory_mb() if self.embedder else 0)
