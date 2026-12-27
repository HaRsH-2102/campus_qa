"""Puts it together: search the document, ask the model, return the answer with its pages."""
import re
import time
from pathlib import Path

from .document import read_passages
from .engine import ChatModel, EmbeddingModel
from .search import KeywordSearch, MeaningSearch, merge

DOCUMENT = Path(__file__).resolve().parent.parent / "data" / "aicte_btech_ai_ds.pdf"
NOT_FOUND = "This is not in the document."

# "cite_first" is the first version, kept so the before/after test can be repeated.
CITE_FIRST = f"""You answer questions about one document, using only the numbered passages given to you.
- Put the number of the passage you used in square brackets after each fact, like [2].
- Keep the answer to one to three short sentences.
- If two passages disagree, say so and give both versions.
- If the passages do not contain the answer, reply exactly: {NOT_FOUND}
- Never use outside knowledge and never guess a number, name or date."""

QUOTE_FIRST = f"""You answer questions about one document, using only the numbered passages given to you.
Reply in exactly this form:
Quote [passage number]: "the exact words or table row, copied from that passage, that settle the question"
Answer: one to three short, complete sentences that answer the question.

Rules:
- Use a second Quote line only if you need a second passage. If two passages disagree, quote both and say in the answer that the document is inconsistent.
- For yes or no questions, start the answer with Yes or No.
- For a range table, pick the row whose range contains the number asked about.
- The quote must be about the exact thing in the question. A rule or number about something else is not an answer.
- If the passages do not state the answer, reply only: {NOT_FOUND}
- Never use outside knowledge and never guess a number, name or date."""

# A grammar is a template the model cannot leave: either the refusal, or one or two quotes and then an answer.
QUOTE_FIRST_SHAPE = f'''
root   ::= "{NOT_FOUND}" | quote quote? "Answer: " [^\\n]+
quote  ::= "Quote [" [1-5] "]: \\"" [^"\\n]+ "\\"\\n"
'''

PROMPTS = {"cite_first": (CITE_FIRST, None), "quote_first": (QUOTE_FIRST, QUOTE_FIRST_SHAPE)}
REFUSAL = re.compile(r"\bnot (?:in|given in|stated in|specified in|mentioned in|found in|provided in) the "
                     r"(?:document|passages?)", re.I)


def plain(text):
    """Lower case letters and digits only, so line breaks and punctuation do not matter."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def read_reply(reply, found):
    """Splits a quote-first reply into the answer and its quotes, and checks every quote against the page."""
    quotes = []
    for number, words in re.findall(r"Quote\s*\[?(\d+)\]?\s*:\s*(.+)", reply):
        number, words = int(number), words.replace("\\n", " ").strip().strip('"\u201c\u201d')
        if 1 <= number <= len(found) and plain(words):
            quotes.append({"number": number, "words": words,
                           "verified": plain(words) in plain(found[number - 1].text)})
    answer = reply.split("Answer:", 1)[1].strip() if "Answer:" in reply else reply.strip()
    return answer, quotes


class Assistant:
    def __init__(self, search="keyword", prompt="quote_first", passages_shown=5, cpu_only=False):
        self.passages = read_passages(DOCUMENT)
        self.search, self.prompt, self.passages_shown = search, prompt, passages_shown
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
        rules, shape = PROMPTS[self.prompt]
        reply = self.chat.reply(rules, f"Passages:\n{listing}\n\nQuestion: {question}", shape)
        answer, quotes = read_reply(reply, found)
        cited = {q["number"] for q in quotes} | {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
        refused = bool(REFUSAL.search(answer))
        return {
            "question": question, "answer": answer, "refused": refused, "quotes": quotes,
            "quotes_ok": bool(quotes) and all(q["verified"] for q in quotes), "raw": reply,
            "seconds": round(time.perf_counter() - started, 2),
            "passages": [{"number": n, "page": p.page, "printed": p.printed, "text": p.text,
                          "cited": n in cited} for n, p in enumerate(found, 1)],
        }

    def memory_mb(self):
        return self.chat.memory_mb() + (self.embedder.memory_mb() if self.embedder else 0)
