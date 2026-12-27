"""The final mark for every answer, given by reading the answer next to the PDF page.

C = correct, P = partly correct, N = no usable answer, M = made up (stated as fact, but the document says otherwise).
For questions that are not in the document, C means the assistant correctly said so.
"""
IDS = [f"E{n:02}" for n in range(1, 11)] + [f"H{n:02}" for n in range(1, 11)] + [f"N{n:02}" for n in range(1, 6)]

MARKS = {
    #                               E01 ... E10   H01 ... H10   N01 ... N05
    "keyword_cite_first_gpu": dict(zip(IDS, "NCNMMNCMCC" "CPCPPPMCNN" "CCCCC")),
    "keyword_quote_first_gpu": dict(zip(IDS, "CCCCMCCCCC" "CCCPMMMCMC" "CCCMC")),
    "hybrid_quote_first_gpu": dict(zip(IDS, "CCCCMCCCCC" "MCCMMMMCMC" "CCCMC")),
    "keyword_quote_first_cpu": dict(zip(IDS, "CCCCMCCCCC" "MCMPMMMCMC" "CCCMC")),
}

# Why an answer in the "after" run did not get full marks, or what changed from "before".
NOTES = {
    "E01": "Before: gave only page references, no answer.",
    "E03": "Before: gave only a page reference, no answer.",
    "E04": "Before: took 25/75 from one course's own page instead of the general rule on page 21.",
    "E05": "Right page, wrong row of the grade table. 75 falls in 71-80, which is BB/B+. The quote check raised a warning.",
    "E06": "Before: gave only page references, no answer.",
    "E08": "Before: said one hour equals one credit. Page 15 says two hours.",
    "H02": "Before: quoted the rule but never said whether this student passes.",
    "H04": "Credits are right. It left out the length (3 to 4 weeks), which was half of the question.",
    "H05": "It had both pages (16 and 25) and still said the document is consistent. Before: gave both semesters but did not say they conflict.",
    "H06": "It never saw page 125, where Project II has 7.5 credits, so it wrongly said the document is consistent.",
    "H07": "Needs totals from three pages compared with each other. The search found none of those pages (25 to 27), and it guessed instead of refusing.",
    "H09": "Found one of the two courses (PC204), then invented the second. The quote check raised a warning.",
    "H10": "Before: gave only page references, no answer.",
    "N04": "Took the 40% pass mark and called it an attendance rule. The document gives no attendance percentage. Before: refused correctly.",
}
