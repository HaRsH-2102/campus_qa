# Campus Desk

Ask questions about a 157 page curriculum and get an answer with the page it came from. It runs fully on your laptop. No cloud, no paid API, no internet after setup.

Built for the Reducate.ai AI and Data Science Intern assignment by Harshal More.

![Campus Desk answering a question](docs/screenshot.png)

## Run it

You need Python 3.11 or newer, 8 GB of RAM and 4 GB of free disk space. On Windows:

```powershell
git clone https://github.com/HaRsH-2102/campus-qa.git
cd campus-qa
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python setup_local.py
.venv\Scripts\python app.py
```

`setup_local.py` downloads 2.1 GB once and checks every file. Setup took 7.7 minutes on my connection. It continues where it stopped if the connection drops.

The page opens at http://127.0.0.1:8765. Turn Wi-Fi off and ask again: it still works.

No graphics card is needed. If answers look broken, your graphics driver may be old, so run `app.py --cpu`.

## Results

25 questions: 10 easy, 10 hard, 5 whose answer is not in the document. I changed one thing between the two runs: the model must first copy the exact line it relies on, and only then answer.

| | Before | After |
|---|---|---|
| Fully correct | 12 of 25 (48%) | **18 of 25 (72%)** |
| Easy / hard / not in document | 4 / 3 / 5 | 9 / 5 / 4 |
| Partly correct | 4 | 1 |
| No usable answer | 5 | 0 |
| Made something up | 4 of 25 (16%) | **6 of 25 (24%)** |
| Average response time | 0.6 s | 1.2 s |
| Peak memory (RAM) | 2.6 GB | 2.6 GB |

The change gave more right answers, but also two more confident wrong ones. All 25 questions, answers and marks are in [eval/evaluation_sheet.xlsx](eval/evaluation_sheet.xlsx).

**Two more things I tried**

| | Correct | Made up | Average time | RAM |
|---|---|---|---|---|
| Add a second search model (hybrid search) | 17 | 8 | 1.3 s | 2.7 GB |
| Shipped version without a graphics card | 16 | 8 | 13.3 s | 4.1 GB |

Hybrid search did not help, so I left it out.

**Three worst failures**

1. It said a student needs 40% attendance. The document gives no attendance figure; 40% is the pass mark. This is the worst one, because it points to a real page.
2. It said the document is consistent about Design Thinking and Project II. It is not ([see the list](docs/curriculum_conflicts.md)).
3. It could not compare credit totals across semesters, and guessed.

**Next fixes:** read the tables into real rows and columns, compare every mention of a course in code, and check that the quoted line is about the thing that was asked.

## How it works

1. `assistant/document.py` cuts the PDF into 289 short passages and remembers the page of each.
2. `assistant/search.py` finds the 5 passages that share the most rare words with the question.
3. `assistant/engine.py` runs the model (IBM Granite 4.0 Micro, 3.4 billion parameters) on this computer with llama.cpp.
4. `assistant/qa.py` asks for a quote first and then an answer, and checks that every quote is on the page word for word.
5. `app.py` shows the answer, the page and the marked line. A yellow box appears when a quote does not match.

The quote check gave a warning on 4 of the 6 made up answers, and also on 5 correct ones. A green box shows where an answer came from, not that it is right.

## University list

[universities/university_scoring_sheet.xlsx](universities/university_scoring_sheet.xlsx) ranks 25 private universities by fit for an AI enabled campus. The best ranked universities are often not the best fit, because several already have a campus-wide AI deal. Change a weight in the sheet and the ranking updates.

## Repeat the tests

```powershell
.venv\Scripts\python eval\evaluate.py --prompt cite_first     # before
.venv\Scripts\python eval\evaluate.py --prompt quote_first    # after
.venv\Scripts\python universities\score.py
```

A new run overwrites the saved results file. Answers can differ a little between computers. For the hybrid test, first run `setup_local.py --with-search-model`, then add `--search hybrid`.

## Limits

- Tested only on Windows 11 with an Intel i7-14650HX, 16 GB RAM and an RTX 4060. The Mac (Apple chip) and Linux downloads are set up but not tested.
- Times were measured with the laptop plugged in. On battery the same answers took about 3 seconds, and 7 to 15 seconds at 25% charge, because Windows slows the graphics card.
- 25 questions is a small test. One answer moves the score by 4 points.
- English only. Tables are its weak spot.

### Other computers

There is no ready download for Intel Macs. Install llama.cpp yourself and put `llama-server` inside the `runtime` folder. On Mac and Linux, use `.venv/bin/python` in place of `.venv\Scripts\python`. If Windows says a DLL is missing, install the Microsoft Visual C++ Redistributable (x64).

## AI tools used

Claude Code (Claude Opus 5.6) wrote most of the code, drafted the 25 questions, gave the first marks, researched the universities and drafted this page, under my direction and review. The questions and their answers were saved in the first commit, before the assistant was run.

## Sources and licences

- Document: [AICTE Model Curriculum for B.Tech in AI and Data Science](https://aicte.gov.in/sites/default/files/CS%20%28AIDS%29.pdf), 2021. It belongs to AICTE and is included unchanged so the project runs offline.
- Model: [IBM Granite 4.0 Micro](https://huggingface.co/ibm-granite/granite-4.0-micro-GGUF), Apache 2.0
- Runtime: [llama.cpp](https://github.com/ggml-org/llama.cpp), MIT
- University scores: [NIRF 2025](https://www.nirfindia.org/Rankings/2025/UniversityRanking.html). The source of each AI deal is linked in the sheet.
