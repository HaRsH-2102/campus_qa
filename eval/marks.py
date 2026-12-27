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

# Round 2: the improved version, on the same 25 questions and on 20 new ones that neither version had seen.
UNSEEN_IDS = [f"U{n:02}" for n in range(1, 21)]
ROUND_2 = {
    "improved_questions_gpu": dict(zip(IDS, "CCCCCCCCCC" "CMMMCCCCCP" "CCCCC")),
    "first_unseen_questions_gpu": dict(zip(UNSEEN_IDS, "CCMCCCCCMMMMCCP" "CCCCC")),
    "improved_unseen_questions_gpu": dict(zip(UNSEEN_IDS, "CCCCCCCCCCCCCCC" "CCCCC")),
    "improved_questions_cpu": dict(zip(IDS, "CCCCCCCMCC" "NMMCCCCCCP" "CCCCC")),
    "improved_unseen_questions_cpu": dict(zip(UNSEEN_IDS, "C" * 20)),
}
ROUND_2_NOTES = {
    "E05": "Fixed. Code finds the row for 75 marks.",
    "H02": "Worse. It quoted the right rule, then said 35% is at least 40%. Worded slightly differently, it answers correctly.",
    "H03": "Worse. It mixed in the choices of Professional Elective IV, which are on the same page.",
    "H04": "Worse. It gave the length this time, but said both internships have 1.5 credits. The second has 3.",
    "H05": "Fixed. Code compares the pages.",
    "H06": "Fixed. Code compares the pages.",
    "H07": "Fixed. Code reads the totals from the tables.",
    "H09": "Fixed. Each passage now says which course and semester it belongs to.",
    "H10": "It names Speech Processing, but says all of Professional Elective III is about it. That slot has three choices.",
    "N04": "Fixed. The second look saw that the quoted line is about marks, not attendance, and held the answer back.",
    "U03": "First version read the wrong row of the grade table.",
    "U09": "First version saw only one page and said the document is consistent.",
    "U10": "First version said the document is consistent.",
    "U11": "First version compared single courses instead of semester totals. The automatic check wrongly passed it.",
    "U12": "First version added numbers from the wrong table.",
    "U15": "First version reached the right result with a wrong reason (it said 50% was the final exam mark).",
}
