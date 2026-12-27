# Places where the AICTE curriculum disagrees with itself

`python find_conflicts.py` finds all of these in a few seconds. It uses ordinary code, no AI. I checked each one against the PDF. Page numbers are PDF page numbers.

| What | One place says | Another place says |
|---|---|---|
| Program core credits | 54 (pages 15 and 18) | 55 (page 17) |
| Design Thinking, HS104 | Semester II (page 16) | Semester I (page 25) |
| Independent Project, EEC202 | Semester III (page 19) | Semester IV (page 26) |
| Mathematics III, BS201 | 4 credits (pages 17 and 25) | 3 credits (page 76) |
| Project II, EEC402 | 7 credits (pages 19 and 27) | 7.5 credits (page 125) |
| Environmental Science, AU202 | 0 credits (pages 20 and 26) | 3 credits (page 89) |
| Course code of Mathematics I | BS103 (pages 17 and 25) | MT-102 (page 39) |
| Course code of Sports and Yoga | AU101 (pages 20 and 25) | AU102 (page 46) |

**Why it matters for Reducate:** a university could run this on its own rulebooks before students find the mistakes. It needs no cloud, because it reads private drafts.

**Limit:** the code knows the table layout of this curriculum. Another document needs its own table patterns in `assistant/facts.py`.
