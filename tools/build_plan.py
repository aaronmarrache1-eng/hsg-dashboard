"""Builds data/plan.js for the HSG study dashboard (9 Dec 2026 -> 15 Jan 2027).

Run:  python3 tools/build_plan.py
Task ids are STABLE: ticks in the browser are stored by id, so when replanning
move tasks to other days/times but never rename an existing id.

Phases
  content  : 9 Dec -> 31 Dec  (chapters + Exams by Topic, some practice mixed in)
  pastpaper: 1 Jan -> 14 Jan  (Exams by Date only, timed, then correct)
  exam     : Accounting 15 Jan 09:15. Readiness target for every other subject = 15 Jan.
"""
import json
from datetime import date, timedelta
from pathlib import Path

D = date
FLASH = "Finish with 10 min of this subject's ecoreps Flashcards."
BREAKS = "Take a 10-min ☕ break after ~50 min."

SUBJECTS = [
    {"id": "math", "name": "Mathematics", "short": "Math", "color": "#3b6fd8", "emoji": "📐", "priority": "top", "before": "Ch. 1–6 content (Basics → One-dimensional analysis)"},
    {"id": "micro", "name": "Microeconomics", "short": "Micro", "color": "#1f9d6b", "emoji": "📈", "priority": "top", "before": "Ch. 1–6 summaries, Digressions 1–6, Workbook 1–6"},
    {"id": "law", "name": "Private Law", "short": "Law", "color": "#c0392b", "emoji": "⚖️", "priority": "top", "before": "Nothing yet"},
    {"id": "acc", "name": "Accounting", "short": "Acc", "color": "#d98a00", "emoji": "🧾", "priority": "pass/fail · exam 15 Jan", "before": "Nothing yet"},
    {"id": "pol", "name": "Political Science", "short": "PolSci", "color": "#8e44ad", "emoji": "🏛️", "priority": "medium", "before": "1 Basics + 2 Power (+ Week 1–2 questions)"},
]

# ------------------------------------------------------------------ content queues (id, title, desc)
# Status 9 Dec (user): Math ch. 1–6 content done (Basics, Propositional calculus, Sequences, Series,
# Financial maths, One-dimensional analysis) -> only the ch. 6 exercises (EbT) + ch. 7–9 left.
# Micro: Workbook 5+6 done 9 Dec, rest open. Accounting: nothing. PolSci: 1 Basics + 2 Power done.
# Law: no revision yet -> Exams by Topic + flashcards only.
MATH = [
    ("math-c08", "Math EbT: Functions of one variable (1/3) — ch. 6 exercises", "Exams by Topic → Functions of one variable (most recent exams first). ≈1h30 of questions: attempt first, then watch. Log mistakes."),
    ("math-c09", "Math EbT: Functions of one variable (2/3)", "Exams by Topic → Functions of one variable: next ≈1h30. Attempt first. Log mistakes."),
    ("math-c10", "Math EbT: Functions of one variable (3/3)", "Exams by Topic → Functions of one variable: next ≈1h30. Attempt first. Log mistakes."),
    ("math-c06", "Math 7: Multidimensional analysis (1/2)", "Summary → 7 Multidimensional real analysis (2h54): first half — functions of two variables, partial derivatives."),
    ("math-c07", "Math 7: Multidimensional analysis (2/2)", "Summary → 7, second half — gradient, Hessian, total differential, implicit functions."),
    ("math-c11", "Math EbT: Functions of multiple variables", "Exams by Topic → Functions of multiple variables (3h51): do ≈half, most recent exams first."),
    ("math-c12", "Math 8: Extrema of functions", "Summary → 8 Extrema (1h16): unconstrained + constrained (Lagrange). Write the recipe on your formula sheet."),
    ("math-c13", "Math EbT: Extrema (1/2)", "Exams by Topic → Extrema: ≈1h30 of questions, attempt first. Log mistakes."),
    ("math-c14", "Math EbT: Extrema (2/2)", "Exams by Topic → Extrema: next ≈1h30. Log mistakes."),
    ("math-c15", "Math 9: Probability & statistics (1/3)", "Summary → 9 (3h28): combinatorics, probability rules, conditional probability."),
    ("math-c16", "Math 9: Probability & statistics (2/3)", "Summary → 9: random variables, expected value, variance, distributions."),
    ("math-c17", "Math 9: Probability & statistics (3/3)", "Summary → 9: remaining distributions / statistics videos."),
    ("math-c18", "Math EbT: Probability + Other stuff + formula sheet", "Exams by Topic → Probability (0h44) + Other stuff (0h31). Then Summary → 10 Formulas + 11 Revision Sheet: fill the gaps in your own formula sheet."),
]
MICRO = [
    ("micro-c02", "Micro practice ch. 5–6 (exam MC)", "Exams by Topic → 5 + 6 MC questions (not done 9 Dec). Attempt first, then check. Log mistakes."),
    ("micro-c03", "Micro 7: Costs & Perfect Competition + Digressions 12", "Summary → 7 Costs and Perfect Competition (1h12). Then Digressions ch. 12: read + condense → blurt → check."),
    ("micro-c04", "Micro Digressions 13 + practice ch. 7", "Digressions ch. 13 (read, condense, blurt, check). Then Workbook 12 Costs + 13 Perfect Competition, then Exams by Topic → 7."),
    ("micro-c05", "Micro 8: Monopoly", "Summary → 8 Monopoly (1h25). Notes: MR = MC, deadweight loss, price discrimination."),
    ("micro-c06", "Micro Digressions 14 + practice ch. 8", "Digressions ch. 14. Then Workbook 14 Monopolistic Markets, then Exams by Topic → 8 Monopoly."),
    ("micro-c07", "Micro 9 + 10: Game Theory + Oligopoly", "Summary → 9 Game Theory (0h34) + 10 Oligopoly (0h33). Notes: Nash, dominant strategies, Cournot/Bertrand."),
    ("micro-c08", "Micro Digressions 9 + 15 + practice ch. 9–10", "Digressions ch. 9 + 15. Then Workbook 9 + 15, then Exams by Topic → 9 + 10."),
    ("micro-c09", "Micro Problem Set: Sessions 1–3", "Problem Set → Sessions 1–3. Solve each problem first, then watch."),
    ("micro-c10", "Micro Problem Set: Sessions 4–5", "Problem Set → Sessions 4 + 5. Solve first, then watch."),
    ("micro-c11", "Micro Problem Set: Sessions 6–7", "Problem Set → Sessions 6 + 7. Solve first, then watch."),
    ("micro-c12", "Micro Problem Set: Session 8 + weakest digression", "Problem Set → Session 8. Then redo the digression chapter you find hardest."),
]
LAW = [
    ("law-c03", "Law EbT: Conclusion of a Contract + GTC", "Start with 15 min on the Frameworks tab (contract-claim scheme). Then Exams by Topic → Conclusion of a Contract + General Terms and Conditions: solve each case with the scheme + statute first, then check. Every rule you missed → flashcard."),
    ("law-c04", "Law EbT: Classification of Legal Provisions + Performance", "Exams by Topic → Classification of Legal Provisions + Performance of the Contract. Solve first, then check. Missed rules → flashcards."),
    ("law-c05", "Law EbT: Agency + Authority to Represent", "Frameworks → agency scheme (10 min). Exams by Topic → Agency + Authority to Represent. Solve first, then check."),
    ("law-c06", "Law EbT: Contract Qualification", "Exams by Topic → Contract Qualification. Solve first, then check."),
    ("law-c07", "Law EbT: Tort Law (1/2)", "Frameworks → tort scheme (10 min). Exams by Topic → Tort Law, first half. Solve first, then check."),
    ("law-c08", "Law EbT: Tort Law (2/2)", "Exams by Topic → Tort Law, second half. Solve first, then check."),
    ("law-c09", "Law EbT: Theory Questions", "Exams by Topic → Theory Questions. Answer in writing first, then check. (Skip 'No Longer Relevant'.)"),
    ("law-c10", "Law: Article Chains + all Law flashcards", "Statute Markings → 4 Article Chains to Memorise onto flashcards, then go through every Law flashcard (ecoreps + your own)."),
    ("law-c11", "Law EbT: redo your 2 weakest topics", "Pick the 2 topics with the most mistakes and redo those Exams by Topic cases without looking."),
]
ACC = [
    ("acc-c01", "Accounting 1 + 2: Intro + Double-Entry Bookkeeping", "ecoreps Accounting → Summary → 1 Introduction (0h04) + 2 Double-Entry Bookkeeping (1h18, watch at 1.25x). Do every booking yourself before the video shows it."),
    ("acc-c02", "Accounting 3 + 4: Sole Proprietorship + Trading Business", "Summary → 3 Sole Proprietorship (0h18) + 4 Trading Business (0h31). Book along."),
    ("acc-c03", "Accounting 5 + 6: Production + Payment Transactions", "Summary → 5 Production Business (0h24) + 6 Payment Transactions (0h29). Book along."),
    ("acc-c04", "Accounting 7–9: Depreciation, Receivables, Land & Buildings", "Summary → 7 Depreciation (0h20), 8 Losses from Receivables (0h27), 9 Land and Buildings (0h20)."),
    ("acc-c05", "Accounting 10 + 11: Multi-step P&L + Accruals/Provisions", "Summary → 10 Multi-step P&L + ratios (0h34) + 11 Accruals and Provisions (0h15). Ratio formulas onto a sheet."),
    ("acc-c06", "Accounting 12: Marketable Securities", "Summary → 12 Marketable Securities (0h55)."),
    ("acc-c07", "Accounting 13–15: Joint Stock Co., Valuation Reserves, Appendix", "Summary → 13 Joint Stock Company (0h46), 14 Valuation Reserves (0h32), 15 Appendix."),
    ("acc-c08", "Acc EbT: Trading, Sole prop., Booking entries", "Exams by Topic → Trading business, Sole proprietorship, Interpretation of booking entries. Solve first, then check."),
    ("acc-c09", "Acc EbT: Depreciation/receivables, Payments/production, Inventory", "Exams by Topic → Depreciation and losses of receivables, Payment transactions and production business, Inventory changes."),
    ("acc-c10", "Acc EbT: Profit & cash, Accruals, Land & building", "Exams by Topic → Profit and cash effect, Accruals and provisions, Land and building."),
    ("acc-c11", "Acc EbT: Valuation reserves, Securities, Joint stock co.", "Exams by Topic → Valuation reserves, Marketable securities, Joint stock company."),
    ("acc-c12", "Acc EbT: P&L/ratios, Board decisions, Misc.", "Exams by Topic → P&L and financial ratios, Board of Director decisions, Miscellaneous."),
]
POL = [  # 1 Basics + 2 Power (+ Week 1–2 questions) done
    ("pol-c03", "PolSci 3: Ideology + Week 3 exercises", "Summary → 3 Ideology (0h53). Then Self-Assessment Questions + Practice Exercises → Week 3. Answer in writing first."),
    ("pol-c01", "PolSci 4: Institutions + Week 4 exercises", "Summary → 4 Institutions (0h34). Then Self-Assessment + Practice Exercises → Week 4."),
    ("pol-c02", "PolSci Digital Learning Unit 1 + exercises", "Summary → 5 Digital Learning Unit 1 (0h21) + the unit's own material on the course page. Then its exercises / Week 5 questions."),
    ("pol-c08", "PolSci Digital Learning Unit 2 + exercises", "Digital Learning Unit 2 (course page / ecoreps if released). Write a 1-page summary, then its exercises."),
    ("pol-c09", "PolSci Digital Learning Unit 3 + exercises", "Digital Learning Unit 3 (course page / ecoreps if released). Write a 1-page summary, then its exercises."),
    ("pol-c04", "PolSci 6 + 7: Democracy + Public Policy", "Summary → 6 Democracy (0h47) + 7 Public Policy (0h43), 1.25x. Then Weeks 6–7 exercises."),
    ("pol-c05", "PolSci 8 + Week 8 exercises", "Summary → 8 Strategic Thinking and Action. Then Self-Assessment + Practice Exercises → Week 8."),
    ("pol-c06", "PolSci: one-pagers 1–8 from memory (mock prep)", "A one-page summary per chapter (1–8) from memory, check against ecoreps. Then all PolSci flashcards. (If the December mock is earlier, do this block before it.)"),
]

# ------------------------------------------------------------------ past-paper queues
PP = {
    "acc": [
        ("acc-p01", "Acc MOCK June 2026 (1/2) — exam conditions", "Exams by Date → June 2026, first half of the exam under exam conditions, no notes. Note where you stopped."),
        ("acc-p02", "Acc MOCK June 2026 (2/2) + correct", "Finish June 2026, then correct it fully. List every topic you lost points on."),
        ("acc-p03", "Acc exam March 2026 (timed) + correct", "Exams by Date → March 2026: as much as you can in 2h, then correct."),
        ("acc-p04", "Acc MOCK January 2026 (1/2) — exam conditions", "Exams by Date → January 2026, first half under exam conditions. Note where you stopped."),
        ("acc-p05", "Acc MOCK January 2026 (2/2) + correct", "Finish + correct January 2026. Update your weak-topic list."),
        ("acc-p06", "Acc: weak topics round 1", "Re-do the Exams by Topic sections from your weak-topic list."),
        ("acc-p07", "Acc exam June 2025 (timed) + correct", "Exams by Date → June 2025, timed, then correct."),
        ("acc-p08", "Acc: weak topics round 2 + mistake list", "Re-do every logged mistake from the mocks."),
        ("acc-p09", "Acc exam January 2025 (timed) + correct", "Exams by Date → January 2025, timed, then correct."),
        ("acc-p10", "Acc: final review (light) + pack", "Skim your weak-topic list + booking rules. Pack: ID, student card, allowed calculator, pens. Early night — exam 09:15."),
    ],
    "law": [
        ("law-p01", "Law: Practice Test AS 26/27 (timed)", "Exams by Date → Note + Autumn Sem. 26/27 Practice Test 1. Write it timed with your marked statutes, then check."),
        ("law-p02", "Law exam AS 2025 Main: write (timed)", "Exam conditions, marked statutes only. Don't look at solutions yet."),
        ("law-p03", "Law exam AS 2025 Main: correct + AS 2025 Alt", "Correct AS 2025 Main with the videos; log mistakes. Then attempt AS 2025 Alternative."),
        ("law-p04", "Law exam AS 2024 Main: write (timed)", "Exam conditions."),
        ("law-p05", "Law exam AS 2024 Main: correct", "Correct with the videos at 1.5x. Log mistakes + add missing statute tabs."),
        ("law-p06", "Law exam AS 2024 Alternative: write + correct", "Write it, then correct with videos at 1.5x."),
        ("law-p07", "Law exam AS 2023 Main: write (timed)", "Exam conditions."),
        ("law-p08", "Law exam AS 2023 Main: correct", "Correct with the videos at 1.5x. Log mistakes."),
        ("law-p09", "Law exam AS 2023 Alternative: write + correct", "Write, then correct at 1.5x."),
        ("law-p10", "Law exam AS 2022 Main: write + correct", "Write, then correct at 1.5x."),
        ("law-p11", "Law: mistake list + weakest topic", "Go through your law mistake list. Re-do the 2 weakest Exams by Topic sections."),
        ("law-p12", "Law: frameworks from memory + statute tabs", "Write every framework from memory. Flip through every statute tab."),
    ],
    "micro": [
        ("micro-p01", "Micro exam AS 2024: Part I + II (MC), timed", "Exams by Date → AS 2024 MC parts, timed, no notes. Check + log every wrong answer with the reason."),
        ("micro-p02", "Micro exam AS 2024: Part III + review", "Part III timed, then correct with the videos."),
        ("micro-p03", "Micro exam AS 2023: Part I + II (MC), timed", "MC parts timed. Check + log mistakes."),
        ("micro-p04", "Micro exam AS 2023: Part III + review", "Part III timed, then correct."),
        ("micro-p05", "Micro exam AS 2022 (full, timed)", "All parts, timed. Correct + log mistakes."),
        ("micro-p06", "Micro exam AS 2021 (full, timed)", "All parts, timed. Correct + log mistakes."),
        ("micro-p07", "Micro: mistake list + Digressions blurt", "Re-do every logged mistake. Blurt all digressions, check against the flashcards."),
        ("micro-p08", "Micro exam AS 2020 (full, timed)", "All parts, timed. Correct."),
        ("micro-p09", "Micro exam AS 2019 (full, timed)", "All parts, timed. Correct."),
        ("micro-p10", "Micro exam AS 2018 (full, timed)", "All parts, timed. Correct."),
        ("micro-p11", "Micro exam AS 2017 (full, timed)", "All parts, timed. Correct."),
        ("micro-p12", "Micro: final mistake list", "Re-do every logged mistake from all papers."),
    ],
    "math": [
        ("math-p01", "Math past exam #1 (most recent): write timed", "Exams by Date → most recent exam. Exam conditions, formula sheet only if allowed."),
        ("math-p02", "Math past exam #1: correct + log mistakes", "Correct with the solution videos. Every ✗ into the mistake list."),
        ("math-p03", "Math past exam #2: write timed", "Exams by Date → next most recent exam, timed."),
        ("math-p04", "Math past exam #2: correct", "Correct + log mistakes."),
        ("math-p05", "Math past exam #3: write timed", "Exams by Date → next exam, timed."),
        ("math-p06", "Math past exam #3: correct", "Correct + log mistakes."),
        ("math-p07", "Math: mistake list round 1", "Re-do every ✗ from exams 1–3."),
        ("math-p08", "Math past exam #4: write timed", "Exams by Date → next exam, timed."),
        ("math-p09", "Math past exam #4: correct", "Correct + log mistakes."),
        ("math-p10", "Math past exam #5: write timed", "Exams by Date → next exam, timed."),
        ("math-p11", "Math past exam #5: correct", "Correct + log mistakes."),
        ("math-p12", "Math: mistake list round 2 + formula sheet", "Re-do every remaining ✗. Final pass over the formula sheet."),
    ],
    "pol": [
        ("pol-p01", "PolSci past/mock exam #1 (timed) + correct", "Most recent PolSci exam (ecoreps Exams by Date or the course's mock). Timed, then correct."),
        ("pol-p02", "PolSci past exam #2 (timed) + correct", "Next exam, timed, then correct."),
        ("pol-p03", "PolSci: one-pagers from memory + all flashcards", "Write a one-page summary per chapter from memory, check, then all PolSci Flashcards."),
    ],
}
BA = [  # user 9 Dec: ~10 weekly readings, lecture reviews, flashcards. Done: week of 30 Nov (recording, case, reading, assignment)
    ("ba-c01", "BA: catch up the 9 Dec lecture recording + review", "Watch the missed 9 Dec BA lecture recording at 1.5x. Write a 5-line summary, then make flashcards for every new term."),
    ("ba-c02", "BA 1 Fundamentals of Organizing: lecture review + readings 1–2", "ecoreps BA → Summary → 1 Fundamentals of Organizing (0h50) as the lecture review. Then weekly readings 1–2: 5 key points each onto flashcards."),
    ("ba-c03", "BA 2 New Forms of Organizing: lecture review + readings 3–4", "Summary → 2 New Forms of Organizing (1h16). Then readings 3–4 → key points onto flashcards."),
    ("ba-c04", "BA 3 Strategy: lecture review + readings 5–6", "Summary → 3 Strategy (3.1–3.4, 1h21). Then readings 5–6 → flashcards."),
    ("ba-c05", "BA 4 Innovation: lecture review + reading 7", "Summary → 4 Innovation (1h25). Then reading 7 → flashcards."),
    ("ba-c06", "BA 5 Marketing: lecture review + reading 8", "Summary → 5 Marketing (1h03, use the text if videos are missing). Then reading 8 → flashcards."),
    ("ba-c07", "BA 6 + 7 Supply Chain + Integration: lecture review + readings 9–10", "Summary → 6 Supply Chain + 7 Integration (or your lecture notes). Then readings 9–10 → flashcards."),
    ("ba-c08", "BA exercises: PBL 1 (N26) + PBL 2 (L'Oréal)", "Exercises → PBL 1 + PBL 2. Answer yourself first, then check."),
    ("ba-c09", "BA exercises: PBL 3 (Weisse Arena) + Running Case ON", "Exercises → PBL 3 + Running Case ON (if released)."),
    ("ba-c10", "BA EbT: Part SGMM", "Exams by Topic → Part SGMM. Answer first, then check. Mistakes → flashcards."),
    ("ba-c11", "BA EbT: Part Marketing", "Exams by Topic → Part Marketing. Answer first, then check."),
]
PP["ba"] = [
    ("ba-p01", "BA exam AS 2024 (timed) + correct", "Exams by Date → AS 2024, timed, then correct."),
    ("ba-p02", "BA exam AS 2023 (timed) + correct", "Exams by Date → AS 2023, timed, then correct."),
    ("ba-p03", "BA: readings one-pagers + all BA flashcards", "One page per reading from memory (key arguments), check, then all BA flashcards."),
    ("ba-p04", "BA: mistake list + weakest chapter", "Redo the mistakes from both exams and re-read the weakest chapter."),
]
SUBJECTS.append({"id": "ba", "name": "Business Administration", "short": "BA", "color": "#0f8a9d", "emoji": "💼",
                 "priority": "high", "before": "Week of 30 Nov: recording, case study, reading, assignment"})
QUEUE = {"math": MATH, "micro": MICRO, "law": LAW, "acc": ACC, "pol": POL, "ba": BA}
# User 9 Dec: never cut BA or PolSci; if something has to go, cut Math/Micro Exams-by-Topic practice first.
OPTIONAL_IDS = []  # user 9 Dec: never cut, just add more work (extra evening blocks below)
OPTIONAL = [x for q in QUEUE.values() for x in q if x[0] in OPTIONAL_IDS]
for k in QUEUE:
    QUEUE[k] = [x for x in QUEUE[k] if x[0] not in OPTIONAL_IDS]
CUTTABLE = {"math-c08", "math-c09", "math-c11", "math-c13", "micro-c02"}  # in-app: may be cut if a block has no room

# ------------------------------------------------------------------ slot templates
FULL = [("08:30", "10:15"), ("10:30", "12:15"), ("13:00", "14:45"), ("15:00", "16:45"), ("17:00", "18:00")]
HOME = [("08:30", "10:15"), ("10:30", "12:15"), ("13:15", "15:00"), ("15:15", "17:00")]
# vacation (local vacation time): ~3h morning + ~3h evening (user, 9 Dec)
VACATION = [("08:00", "09:30"), ("09:45", "11:00"), ("17:00", "18:30"), ("18:45", "20:00")]
MORNING = VACATION[:2]

# Fixed days 10–18 Dec (teaching weeks, mirror the existing calendar). subj None + "c" = auto-filled.
PLAN = {
    D(2026, 12, 10): [("10:00", "12:00", "math", "class:Math exercise sheet (prep for 14:15 class)"),
                      ("14:15", "16:00", "math", "class:Math exercises (class)"),
                      ("16:15", "18:00", "micro", "class:Micro lecture (Group 2)"),
                      ("18:45", "19:45", "micro", "c")],
    D(2026, 12, 11): [("08:15", "10:00", "law", "class:Law exercises (class)"), ("10:15", "12:00", "ba", "class:BA exercises (class)"),
                      ("12:15", "14:00", "micro", "class:Micro exercises (class)"),
                      # 15:45 Law EbT + 17:30 PolSci 3 missed (user, 15 Dec) -> Thu 17 / Wed 16 mornings (gym stopped)
                      ],
    D(2026, 12, 12): [("", "", None, "trip")],
    D(2026, 12, 13): [("", "", None, "trip")],
    D(2026, 12, 14): [("08:15", "10:00", "law", "class:Law exercises (online)"), ("12:45", "14:30", "law", "c"),
                      ("14:45", "16:00", "acc", "c"), ("16:15", "18:00", "law", "class:Private Law lecture"),
                      ("18:15", "21:00", "acc", "class:Accounting lecture")],
    D(2026, 12, 15): [("10:15", "12:00", "math", "class:Math lecture"), ("12:45", "14:15", "math", "class:Math: rework today's lecture"),
                      ("15:30", "18:00", "micro", "c"), ("18:45", "19:45", "ba", "c")],
    D(2026, 12, 16): [("07:30", "09:15", "pol", "id:pol-c03"),  # gym stopped 15 Dec; missed Fri 11
                      ("09:30", "11:15", "ba", "class:BA: this week's lecture recording (+ flashcards for new terms)"),
                      ("12:45", "14:30", "math", "c"), ("14:45", "16:00", "pol", "c"),
                      ("16:15", "18:00", "pol", "class:PolSci lecture (if it takes place)"), ("18:45", "19:45", "acc", "c")],
    D(2026, 12, 17): [("07:30", "09:15", "law", "id:law-c03"),  # gym stopped 15 Dec; missed Fri 11
                      ("10:00", "12:00", "math", "class:Math exercise sheet (prep for 14:15 class)"),
                      ("14:15", "16:00", "math", "class:Math exercises (class)"),
                      ("16:15", "18:00", "micro", "class:Micro lecture (Group 2)"), ("18:45", "19:45", "law", "c")],
    D(2026, 12, 18): [("08:15", "10:00", "micro", "class:Micro exercises (class)"), ("10:15", "12:00", "ba", "class:BA exercises (class)"),
                      ("12:45", "14:00", "ba", "c"), ("14:15", "15:45", "pol", "c"),
                      ("16:00", "17:30", "pol", "c"), ("17:30", "18:30", "acc", "c")],
}
# 19 Dec -> 14 Jan: (slots, special) ; special: list of (slot index, "catchup")
TRAVEL = {D(2026, 12, 23): "✈️ Travel day — no study blocks", D(2027, 1, 7): "✈️ Travel home — no study blocks"}
OFF_DAYS = {D(2026, 12, 25): "🎄 Christmas — day off"}
TRIP_DAYS = {D(2026, 12, 12), D(2026, 12, 13)}
VACATION_DAYS = set()
SLOTS = {}
EXTRA_EVENING = {D(2026, 12, 28), D(2026, 12, 30)}  # ➕ extra blocks so nothing is cut
d0 = D(2026, 12, 19)
while d0 <= D(2027, 1, 14):
    if d0 in TRAVEL or d0 in OFF_DAYS:
        pass
    elif D(2026, 12, 19) <= d0 <= D(2026, 12, 22):
        SLOTS[d0] = (FULL, [4] if d0 == D(2026, 12, 19) else [])  # Sat 19: last hour = Catch-up + weekly review
    elif D(2026, 12, 24) <= d0 <= D(2027, 1, 6):
        VACATION_DAYS.add(d0)
        if d0 in (D(2026, 12, 24), D(2027, 1, 1)):
            SLOTS[d0] = (MORNING, [])
        elif d0 == D(2026, 12, 31):
            SLOTS[d0] = (VACATION[:3], [])
        elif d0 in EXTRA_EVENING:
            SLOTS[d0] = (VACATION + [("20:15", "21:30")], [])
        else:
            SLOTS[d0] = (VACATION, [3] if d0.weekday() == 6 else [])
    elif d0 == D(2027, 1, 14):
        SLOTS[d0] = (HOME[:2], [])
    else:
        SLOTS[d0] = (HOME, [3] if d0.weekday() == 6 else [])
    d0 += timedelta(days=1)

START, EXAM = D(2026, 12, 10), D(2027, 1, 15)
# Past-paper phase per subject (2 weeks before 15 Jan for Acc + Law; the others' exams are 18 Jan–20 Feb,
# so their past-paper phase starts 4 Jan and keeps going after 15 Jan until their exam).
PP_START = {"acc": D(2027, 1, 1), "law": D(2027, 1, 1), "math": D(2027, 1, 4), "micro": D(2027, 1, 4), "ba": D(2027, 1, 4), "pol": D(2027, 1, 4)}
CONTENT_DEADLINE = {s: PP_START[s] - timedelta(days=1) for s in PP_START}
CONTENT_DEADLINE["acc"] = D(2026, 12, 30)
WEIGHT = {"acc": 1.3, "law": 1.25, "math": 1.0, "micro": 1.0, "ba": 0.85, "pol": 0.9}
PP_QUOTA = {"acc": 9, "law": 9, "math": 8, "micro": 8, "ba": 4, "pol": 3}  # blocks before 15 Jan (acc-p10 fixed on 14 Jan)

def mins(a, b):
    h1, m1 = map(int, a.split(":")); h2, m2 = map(int, b.split(":"))
    return (h2 * 60 + m2) - (h1 * 60 + m1)

cq = {k: list(v) for k, v in QUEUE.items()}
# blocks pinned to a given slot ("id:<task id>") are taken out of the auto-fill queue first
PINNED = {k[3:]: None for slots in PLAN.values() for (_, _, _, k) in slots if k.startswith("id:")}
for s_ in cq:
    for x in list(cq[s_]):
        if x[0] in PINNED:
            PINNED[x[0]] = x; cq[s_].remove(x)
pq = {k: list(v) for k, v in PP.items()}
acc_final = [x for x in pq["acc"] if x[0] == "acc-p10"][0]
pq["acc"].remove(acc_final)
pp_used = {k: 0 for k in PP}
tasks, days = [], {}

def add(day, task):
    task["date"] = str(day)
    if day in VACATION_DAYS and task.get("start"):
        task["tz"] = "local"
    tasks.append(task)
    days.setdefault(str(day), []).append(task["id"])

def place(day, a, b, subj, item, phase):
    tid, title, desc = item
    add(day, {"id": tid, "subj": subj, "kind": "study", "phase": phase, "title": title,
              "desc": desc + " " + BREAKS + " " + FLASH, "start": a, "end": b, "min": mins(a, b),
              **({"cut": True} if tid in CUTTABLE else {}), **({"extraBlock": True} if a == "20:15" else {})})

def catchup(day, a, b):
    add(day, {"id": f"catchup-{day}", "subj": None, "kind": "catchup", "phase": None, "title": "Catch-up + weekly review",
              "desc": "1) Finish anything overdue (the dashboard's Overdue list). 2) Re-do this week's ✗ mistakes. 3) Tap 'Report to Claude' and paste it into /replan so the plan + calendar get updated.",
              "start": a, "end": b, "min": mins(a, b)})

def pick(day, used_today, last):
    best, bs = None, 0
    for s in QUEUE:
        if cq[s]:
            ph = "content"
            left = (CONTENT_DEADLINE[s] - day).days + 1
            score = len(cq[s]) / max(0.5, left) * WEIGHT[s]
            if day > CONTENT_DEADLINE[s]:
                score *= 10  # overdue content first
        elif day >= PP_START[s] and pq[s] and pp_used[s] < PP_QUOTA[s]:
            ph = "pastpaper"
            left = (D(2027, 1, 14) - day).days + 1
            score = (PP_QUOTA[s] - pp_used[s]) / max(0.5, left) * WEIGHT[s]
        else:
            continue
        if s == last:
            score *= 0.05
        elif s in used_today:
            score *= 0.4
        if score > bs:
            best, bs = (s, ph), score
    return best

day = START
while day < EXAM:
    used, last = [], None
    if day in PLAN:
        for (a, b, subj, kind) in PLAN[day]:
            if kind == "c":
                if subj is None:
                    subj, _ = pick(day, used, last)
                place(day, a, b, subj, cq[subj].pop(0), "content"); used.append(subj); last = subj
            elif kind.startswith("id:"):
                place(day, a, b, subj, PINNED[kind[3:]], "content"); used.append(subj); last = subj
            elif kind == "trip":
                add(day, {"id": f"trip-{day}", "subj": None, "kind": "note", "phase": None, "title": "🧳 Weekend trip — no study",
                          "desc": "Optional: 10 min of Micro Digressions flashcards on the way.", "start": "", "end": "", "min": 0})
            elif kind.startswith("class:"):
                add(day, {"id": f"class-{day}-{a.replace(':','')}", "subj": subj, "kind": "class", "phase": None,
                          "title": kind[6:], "desc": "", "start": a, "end": b, "min": mins(a, b)})
    elif day in SLOTS:
        slots, special = SLOTS[day]
        for i, (a, b) in enumerate(slots):
            if i in special:
                catchup(day, a, b); continue
            if day == D(2027, 1, 14) and i == 0:
                place(day, a, b, "acc", acc_final, "pastpaper"); continue
            p = pick(day, used, last)
            if p is None:
                add(day, {"id": f"buffer-{day}-{a.replace(':','')}", "subj": None, "kind": "catchup", "phase": None,
                          "title": "⏳ Buffer: overdue blocks or weakest topic", "desc": "Use it for anything overdue; otherwise your weakest topic.",
                          "start": a, "end": b, "min": mins(a, b)})
                continue
            s, ph = p
            if ph == "content":
                place(day, a, b, s, cq[s].pop(0), "content")
            else:
                place(day, a, b, s, pq[s].pop(0), "pastpaper"); pp_used[s] += 1
            used.append(s); last = s
    elif day in TRAVEL:
        add(day, {"id": f"travel-{day}", "subj": None, "kind": "note", "phase": None, "title": TRAVEL[day],
                  "desc": "Flashcards on the plane count — tick the flashcard task.", "start": "", "end": "", "min": 0})
    elif day in OFF_DAYS:
        add(day, {"id": f"off-{day}", "subj": None, "kind": "note", "phase": None, "title": OFF_DAYS[day], "desc": "", "start": "", "end": "", "min": 0})
    day += timedelta(days=1)

add(EXAM, {"id": "exam-acc", "subj": "acc", "kind": "exam", "phase": None, "title": "ACCOUNTING EXAM 09:15–12:15",
           "desc": "Pass/fail. Bring ID, student card, allowed calculator.", "start": "09:15", "end": "12:15", "min": 0})

# ------------------------------------------------------------------ daily German (routine, not counted in progress)
day = START
while day < EXAM:
    add(day, {"id": f"de-{day}", "subj": None, "kind": "routine", "phase": None, "title": "🇩🇪 German 30 min (Deutsch A1 app)",
              "desc": "Your daily German session in the Deutsch A1 app: https://aaronmarrache1-eng.github.io/deutsch-a1/", "start": "", "end": "", "min": 30})
    day += timedelta(days=1)

# ------------------------------------------------------------------ daily flashcard review (spaced)
by_date = {}
for t in tasks:
    by_date.setdefault(t["date"], []).append(t)

def studied(dt, back):
    s = []
    for k in range(1, back + 1):
        for t in by_date.get(str(dt - timedelta(days=k)), []):
            if t["kind"] == "study" and t["subj"] not in s:
                s.append(t["subj"])
    return s

short = {s["id"]: s["short"] for s in SUBJECTS}
day = START
while day < EXAM:
    if day in TRIP_DAYS or day in OFF_DAYS:
        day += timedelta(days=1); continue
    recent = studied(day, 3)
    if day.weekday() == 6:
        title, m = "🃏 Weekly flashcard sweep (30 min)", 30
        desc = "Flashcards for EVERY subject: Micro Digressions, Law rules + article chains, Acc booking rules, Math formula sheet, BA readings + terms, PolSci. Anything you miss → star it for tomorrow."
    elif day >= D(2027, 1, 1):
        title, m = "🃏 Flashcards: mistake cards + Micro Digressions (20 min)", 20
        desc = "Turn yesterday's past-paper mistakes into flashcards and review all mistake cards. Then 5 min Micro Digressions + 5 min BA terms."
    else:
        names = [short[s] for s in recent if s != "micro"]
        title, m = "🃏 Flashcard review (20 min)", 20
        desc = ("Spaced review of the last 3 days: Micro Digressions (always, 5 min)" + (" + " + ", ".join(names) if names else "")
                + " flashcards (ecoreps + your own BA reading cards). Do it on the train, the plane or right after breakfast.")
    add(day, {"id": f"fc-{day}", "subj": None, "kind": "flash", "phase": None, "title": title, "desc": desc, "start": "", "end": "", "min": m})
    day += timedelta(days=1)

order = {t["id"]: t for t in tasks}
for d_, ids in days.items():
    ids.sort(key=lambda i: (order[i]["start"] != "", order[i]["start"]))

for tid, title, desc in OPTIONAL:  # extras: not on a day, shown in the Extras list
    tasks.append({"id": tid, "subj": tid.split("-")[0], "kind": "study", "phase": "content", "title": title,
                  "desc": desc + " " + BREAKS + " " + FLASH, "start": "", "end": "", "min": 90, "date": "", "extra": True})
left = {k: [x[0] for x in v] for k, v in cq.items() if v}
assert not left, f"content not scheduled: {left}"
pleft = {k: [x[1] for x in v] for k, v in pq.items() if v}
last_content = {s: max(t["date"] for t in tasks if t["subj"] == s and t["phase"] == "content" and t["date"]) for s in QUEUE}

plan = {
    "version": "2026-12-15.1",
    "replannedOn": "2026-12-15",  # app: drop in-browser moves made under an older plan, days before this count as handled
    "start": str(START), "ppStart": {s: str(v) for s, v in PP_START.items()}, "examDay": str(EXAM),
    "contentDeadline": {s: str(v) for s, v in CONTENT_DEADLINE.items()}, "ppEnd": "2027-01-14", "pinned": ["acc-p10"],
    "subjects": SUBJECTS,
    "tasks": tasks, "days": days,
    "afterExam": pleft,
    "notes": [
        "Replanned 15 Dec: Fri 11 afternoon missed (Law EbT Conclusion + GTC -> Thu 17 07:30, PolSci 3 -> Wed 16 07:30). Gym stopped, so Mon–Thu mornings are free from 07:30.",
        "Plan starts 10 Dec. Heavy full days 19–22 Dec, vacation ~23 Dec–7 Jan at 3h morning + 3h evening (local time), Christmas off.",
        "Past papers: Accounting + Law from 1 Jan, Math, Micro, BA, PolSci from 4 Jan (their exams are 18 Jan–20 Feb, so past papers continue after 15 Jan).",
        "Nothing is cut. To fit everything (incl. all BA + PolSci past papers) a few days have an extra evening block (marked ➕ extra block).",
        "Vacation dates are an estimate (23 Dec → 7 Jan). Tell Claude the real flights and the plan gets re-run.",
    ],
}
out = Path(__file__).resolve().parent.parent / "data" / "plan.js"
out.write_text("window.PLAN = " + json.dumps(plan, ensure_ascii=False, indent=0) + ";\n")
from collections import Counter
print("tasks", len(tasks))
print("content ends:", last_content)
print("pp scheduled:", pp_used, "| after 15 Jan:", {k: len(v) for k, v in pleft.items()})
print("buffers:", [t["date"] for t in tasks if t["id"].startswith("buffer")])
