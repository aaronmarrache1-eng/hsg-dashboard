"""Builds data/plan.js for the HSG study dashboard (19 Dec 2026 -> last exam 11 Feb 2027).

Run:  python3 tools/build_plan.py
Task ids are STABLE: ticks in the browser are stored by id, so when replanning
move tasks to other days/times but never rename an existing id.

Plan v2 (18 Dec 2026): rebuilt from the user's status update and built BACKWARDS from the exam dates:
  Acc 15 Jan · Law 20 Jan · BA 26 Jan · Micro 28 Jan · Math 2 Feb · PolSci 4 Feb · History 11 Feb
Each subject: content -> past papers ONLY from PP_START (2-3 weeks before its exam, Acc ~1.5 weeks)
-> final light review the day before -> exam. A subject whose content is done early may start past papers early.
Plan v3 (18 Dec, later): Micro 8+8, Law slide reviews + real workbook, BA/PolSci mocks, History only from 4 Feb.
Cram load (user): full 8h days 19-21 Dec, 4 x 1h a day on vacation 23 Dec-4 Jan, 4 x 2h blocks a day from 5 Jan.
"""
import json
from datetime import date, timedelta
from pathlib import Path

D = date
FLASH = "Finish with 10 min of this subject's ecoreps Flashcards."
BREAKS = "Take a 10-min ☕ break after ~50 min."

SUBJECTS = [
    {"id": "math", "name": "Mathematics", "short": "Math", "color": "#3b6fd8", "emoji": "📐", "priority": "top · exam 2 Feb", "before": "All theory ch. 1–9 + EbT up to one-dimensional analysis"},
    {"id": "micro", "name": "Microeconomics", "short": "Micro", "color": "#1f9d6b", "emoji": "📈", "priority": "top · exam 28 Jan", "before": "All theory (ecoreps summaries + digressions)"},
    {"id": "law", "name": "Private Law", "short": "Law", "color": "#c0392b", "emoji": "⚖️", "priority": "top · exam 20 Jan", "before": "Nothing yet"},
    {"id": "acc", "name": "Accounting", "short": "Acc", "color": "#d98a00", "emoji": "🧾", "priority": "pass/fail · exam 15 Jan 09:15", "before": "Nothing yet"},
    {"id": "ba", "name": "Business Administration", "short": "BA", "color": "#0f8a9d", "emoji": "💼", "priority": "high · exam 26 Jan", "before": "Week of 30 Nov: recording, case study, reading, assignment"},
    {"id": "pol", "name": "Political Science", "short": "PolSci", "color": "#8e44ad", "emoji": "🏛️", "priority": "medium · exam 4 Feb", "before": "1 Basics + 2 Power (+ Week 1–2 questions)"},
    {"id": "hist", "name": "History", "short": "History", "color": "#7a5c3e", "emoji": "📜", "priority": "medium · exam 11 Feb", "before": "Lectures attended; no revision yet"},
]

# ------------------------------------------------------------------ content queues v2 (user, 18 Dec)
# Micro: theory done. Left = lecture slides per topic (~1.5h each) + exercise slides per topic (~2h each).
# User (18 Dec): 8 lecture slide decks (1h30-2h each) + 8 exercise slide sets (~2h each).
MICRO = []
for i in range(1, 9):
    MICRO.append((f"micro-s{i:02d}", f"Micro lecture slides: topic {i}/8",
                  f"Lecture slides, topic {i} of 8 (1h30–2h). Go through every slide: rework each graph and derivation yourself, note anything the ecoreps theory didn't cover. New definitions → flashcards."))
    MICRO.append((f"micro-e{i:02d}", f"Micro exercise slides: set {i}/8",
                  f"Exercise slides, set {i} of 8 (~2h). Solve every exercise yourself first, then compare with the solution. Log every mistake with the reason."))
# Math: theory done. Only Exams by Topic for everything after one-dimensional analysis.
MATH = [
    ("math-t01", "Math EbT: Functions of multiple variables (1/2)", "Exams by Topic → Functions of multiple variables, most recent exams first. Attempt each question before the video. Log mistakes."),
    ("math-t02", "Math EbT: Functions of multiple variables (2/2)", "Exams by Topic → Functions of multiple variables: the rest. Attempt first. Log mistakes."),
    ("math-t03", "Math EbT: Extrema (1/2)", "Exams by Topic → Extrema (unconstrained + Lagrange). Attempt first. Log mistakes."),
    ("math-t04", "Math EbT: Extrema (2/2)", "Exams by Topic → Extrema: the rest. Log mistakes."),
    ("math-t05", "Math EbT: Probability + Other stuff + formula sheet", "Exams by Topic → Probability + Other stuff. Then fill the gaps in your own formula sheet (Summary → 10 Formulas + 11 Revision Sheet)."),
]
# Law (exam 20 Jan, user lets Claude choose). The workbook = old exam cases (Contract Law AS 2012-2021, Liability 2020-22,
# full exams 2022 + AS 2023, solutions in parts E-G). User (18 Dec): brief slide review BEFORE each workbook part.
# Content = 3 brief slide reviews + workbook AS 2012-2018 + the liability sets. The newer cases (AS 2019-2021) and the two
# full exams count as past papers (they are old exams) and go into the past-paper window.
WB = "Workbook in Claude Code: type /law-case {blk} (then /law-case next after each case). Answer each case like the exam: claim method (who wants what from whom on what legal basis), requirements one by one with the article, subsumption, conclusion. Claude grades it against the markscheme (structure, articles, key terms) and shows the model answer"
LAW = [
    ("law-r01", "Law slides review (brief) 1: conclusion, validity, agency", "Skim YOUR lecture slides fast (max ~75 min, no notes rewriting): conclusion of contract + GTC, capacity, voidness (art. 19/20 CO), contestability (art. 21–31 CO), agency (art. 32–40 CO). Then workbook part A (Instructions on Solving Cases, p. 5–13): learn the 6-step test scheme + the agency scheme."),
    ("law-b01", "Law Workbook: Contract Law AS 2012", WB.format(blk="law-b01") + " (7 cases, workbook p. 15). Missed rules → flashcards."),
    ("law-b02", "Law Workbook: Contract Law AS 2013 + 2014", WB.format(blk="law-b02") + " (12 cases, p. 29 + 39). Missed rules → flashcards."),
    ("law-r02", "Law slides review (brief) 2: contract types, performance, breach", "Skim the slides fast (max ~75 min): contract qualification (sale, work, mandate, innominate), performance (art. 68 ff. CO), default, warranty for defects, art. 97 + 101 CO. Then workbook test scheme steps 4–6 once more."),
    ("law-b03", "Law Workbook: Contract Law AS 2015 + 2016", WB.format(blk="law-b03") + " (10 cases, p. 49 + 59). Missed rules → flashcards."),
    ("law-b04", "Law Workbook: Contract Law AS 2017 + 2018", WB.format(blk="law-b04") + " (12 cases, p. 73 + 83). Missed rules → flashcards."),
    ("law-r03", "Law slides review (brief) 3: liability / tort", "Skim the liability slides fast (max ~75 min): art. 41 ff. CO (fault liability: damage, unlawfulness, causation, fault), causal liabilities (art. 55, 56, 58 CO, product liability), contract vs tort (art. 97 vs 41). Write the tort scheme on one page."),
    ("law-b05", "Law Workbook: Liability Spring 2020 + Autumn 2021", WB.format(blk="law-b05") + " (part C p. 143 + 147)."),
    ("law-b06", "Law Workbook: Liability Spring 2022 NHP + Spring 2022", WB.format(blk="law-b06") + " (p. 151 + 155). Then /law-case status: put your most-missed articles onto flashcards."),
]
# BA: all slides + readings, the case studies, then the mock and iterations.
# 20 Dec (user): every case belongs in the plan, in the course's own order: PBL 1 N26, PBL 2 L'Oréal, PBL 3-5 Weisse Arena,
# PBL 6 Appenzeller, and the running case ON = one touchpoint per chapter (A→TP1 ... E→TP5). Each case sits right after its lecture.
# Files are in ~/Downloads. Exam = an unfamiliar case with the same thinking moves, so: answer first, then check.
CASE = "Answer every question in writing BEFORE you open any solution (exam style: name the concept, apply it to the case, justify why it matters more than the alternative). Then check against the exercise slides / your lecture notes. Every missed concept → flashcard."
TP = "Running case ON (Case_Study_ON_EN-1.pdf). Read chapter {ch} (only the case facts count, not the internet). Then do the touchpoint task yourself on paper as 3 slides' worth of points: {task}. Then check against the lecture slides of that block. The exam does the same moves on a company you have never seen."
BA = [
    ("ba-s01", "BA slides 1 Fundamentals of Organizing + readings 1–2", "Lecture slides 1 (use ecoreps Summary → 1 as a shortcut where it covers the slides). Readings 1–2: 5 key points each → flashcards. Include the missed 9 Dec recording's content."),
    ("ba-s02", "BA slides 2 New Forms of Organizing + readings 3–4", "Lecture slides 2 (ecoreps Summary → 2). Readings 3–4 → key points onto flashcards."),
    ("ba-k01", "BA case PBL 1: N26 (growth or cash flow?)", "M02_EN_Case Text N26.pdf (6 p.). Questions from M02_EN_ExerciseSlides_PBL1.pdf: 1) main challenges, located in the SGMM; 2) the biggest threat: your criterion + the causal chain; 3) stakeholders by influence and affectedness → consequence for the business model. " + CASE),
    ("ba-t01", "BA running case ON: chapter A + Touchpoint 1 (analysis + stakeholders)", TP.format(ch="A (founding, growth, market, what keeps ON busy, stakeholders, three voices)", task="Block 1 = the challenges from the tension between environment and internal design, with the causal chain, and WHY your most critical one beats the others; Block 2 = stakeholder map (influence × affectedness) + implication for strategic decisions; then: does your most influential stakeholder intensify your most critical challenge? (M03_BA A Exercise Slides_TP1_Grp5.pdf). Common weakness: describing instead of justifying")),
    ("ba-s03", "BA slides 3 Strategy + readings 5–6", "Lecture slides 3 (ecoreps Summary → 3). Readings 5–6 → flashcards."),
    ("ba-k02", "BA case PBL 2: L'Oréal (strategy + M&A)", "M04 - EN - Case Text - L'Oréal.pdf (5 p.). The 4 PBL 2 questions: 1) L'Oréal's strategy: what is its success based on, which success factors can be protected? 2) A competitor has 10 years and plenty of money: which factors could it build, which not, and your evidence? 3) For and against growth through M&A, and alternatives? 4) Mugler: integrate for synergies or preserve the brand — where do you draw the line and what does it cost? Check with M04_BA_A_ExerciseSlides_PBL2_EN.pdf. " + CASE),
    ("ba-s04", "BA slides 4 Innovation + reading 7", "Lecture slides 4 (ecoreps Summary → 4). Reading 7 → flashcards."),
    ("ba-k03", "BA case PBL 3: Weisse Arena (exploit or explore?)", "EN - Case Study - Weisse Arena-1.pdf (15 p.). The question: the snow-sports market shrinks structurally — improve the existing business or open something new (the 3 strategic directions in the case), incl. Q4 giving up a brand (chains + order of magnitude). Check with M05_ExerciseSlides_PBL3.pdf. Keep your notes: PBL 4 + 5 use the same case. " + CASE),
    ("ba-t02", "BA running case ON: chapter B + Touchpoint 2 (strategy)", TP.format(ch="B (strategic question, competitive landscape, ON's resource base: what is hard to copy?)", task="choose a development path (where should ON grow?) with reasons, decide the trade-off and name its price; test it against the critical challenge from TP1. Basis: readings W4 + W5")),
    ("ba-s05", "BA slides 5 Marketing + reading 8", "Lecture slides 5 (ecoreps Summary → 5; BA Week 7 - Summary.pdf). Reading 8 (= Reading W7: the segmentation tools) → flashcards."),
    ("ba-k04", "BA case PBL 4 + 5: Weisse Arena (segmentation; price + channel)", "BA A_PBL4 Assignment WeisseArena.pdf (3 questions: segment, target, position; the sheet names the tool from Reading W7) + BA A_PBL5 Assignment WeisseArena.pdf (price response by segment for +10 % day pass 85 → ~94 CHF: calculate it traceably, then the channel decision). Whoever makes a choice names what speaks against it. " + CASE),
    ("ba-t03", "BA running case ON: chapter C + Touchpoint 3 (market access + marketing)", TP.format(ch="C (pricing question, channel question, communication + brand positioning, coherence)", task="the pricing decision, the channel decision and the positioning, and whether the three are COHERENT; here no one tells you which tool to use, picking it is part of the answer")),
    ("ba-s06", "BA slides 6 + 7 Supply Chain + Integration + readings 9–10", "Lecture slides 6 + 7 (ecoreps Summary → 6 + 7). Readings 9–10 → flashcards."),
    ("ba-k05", "BA case PBL 6: Appenzeller / Brauerei Locher (make or buy)", "M10_EN_Case Study Appenzeller Bier.pdf + PBL6_Assignment Appenzeller.pdf: make or buy for the filling line (145,000 hl/yr, in-house full cost CHF 18.40/hl vs the contract bottler's offer; line fully depreciated, replace by 2029). Calculation must be traceable; then the strategic arguments beyond cost. " + CASE),
    ("ba-t04", "BA running case ON: chapter D + Touchpoint 4 (supply chain + operations)", TP.format(ch="D (supply chain + operations, data as a management tool and its blind spots, sustainability: ambition meets reality)", task="supply chain, make-or-buy, cost structure, sustainability; the procedure is not given, choose it yourself like in PBL 6")),
    ("ba-t05", "BA running case ON: chapter E + Touchpoint 5 (integration)", TP.format(ch="E (what holds ON together and pulls it apart, how ON is changing, the executive letter, open questions)", task="the business model and design dimensions as one picture; link TP1 challenge → TP2 strategy → TP3 market → TP4 operations and say where they contradict each other")),
]
# PolSci: no progress since 6 Dec. Topics 3, 4, 6, 7, 8 + Digital Learning Units 1-3, each with its exercises. Then the mock (user sends it) in iterations.
POL = [
    ("pol-t03", "PolSci topic 3: Ideology + exercises", "Summary → 3 Ideology (0h53). Then Self-Assessment Questions + Practice Exercises → Week 3. Answer in writing first."),
    ("pol-t04", "PolSci topic 4: Institutions + exercises", "Summary → 4 Institutions (0h34). Then Self-Assessment + Practice Exercises → Week 4."),
    ("pol-d01", "PolSci Digital Learning Unit 1 + exercises", "Summary → 5 Digital Learning Unit 1 + the unit on the course page. Then its exercises."),
    ("pol-t06", "PolSci topic 6: Democracy + exercises", "Summary → 6 Democracy (0h47). Then Week 6 exercises."),
    ("pol-d02", "PolSci Digital Learning Unit 2 + exercises", "Digital Learning Unit 2 (course page / ecoreps). 1-page summary, then its exercises."),
    ("pol-t07", "PolSci topic 7: Public Policy + exercises", "Summary → 7 Public Policy (0h43). Then Week 7 exercises."),
    ("pol-d03", "PolSci Digital Learning Unit 3 + exercises", "Digital Learning Unit 3 (course page / ecoreps). 1-page summary, then its exercises."),
    ("pol-t08", "PolSci topic 8: Strategic Thinking + exercises", "Summary → 8 Strategic Thinking and Action. Then Week 8 exercises."),
]
# Accounting: summaries per topic, then straight to past papers (Exams by Topic dropped, user).
ACC = [
    ("acc-s01", "Accounting summary 1 + 2: Intro + Double-Entry Bookkeeping", "ecoreps Accounting → Summary → 1 Introduction + 2 Double-Entry Bookkeeping (1.25x). Do every booking yourself before the video shows it. Write your own 1-page summary."),
    ("acc-s02", "Accounting summary 3 + 4: Sole Proprietorship + Trading Business", "Summary → 3 + 4. Book along. 1-page summary."),
    ("acc-s03", "Accounting summary 5 + 6: Production + Payment Transactions", "Summary → 5 + 6. Book along. 1-page summary."),
    ("acc-s04", "Accounting summary 7–9: Depreciation, Receivables, Land & Buildings", "Summary → 7, 8, 9. Book along. 1-page summary."),
    ("acc-s05", "Accounting summary 10 + 11: Multi-step P&L + Accruals/Provisions", "Summary → 10 + 11. Ratio formulas onto a sheet."),
    ("acc-s06", "Accounting summary 12: Marketable Securities", "Summary → 12. Book along."),
    ("acc-s07", "Accounting summary 13–15: Joint Stock Co., Valuation Reserves, Appendix", "Summary → 13, 14, 15. Book along."),
]
# History (exam 11 Feb): user (18 Dec) starts History revision only in February. Placeholder blocks until the user says what material exists.
HIST = [
    ("hist-c01", "History: material check + exam topic list", "Collect every History lecture slide set, reading and your notes. Check the exam format + any sample/past questions. Make a topic list. Tell Claude what you found so the next History blocks get exact instructions."),
    ("hist-c02", "History: lectures 1–3 → summary", "Lecture slides + notes 1–3: one-page summary each (events, dates, causes, key terms). Key terms → flashcards."),
    ("hist-c03", "History: lectures 4–6 → summary", "Lectures 4–6: one-page summary each. Key terms → flashcards."),
    ("hist-c04", "History: lectures 7–9 → summary", "Lectures 7–9: one-page summary each. Key terms → flashcards."),
    ("hist-c05", "History: lectures 10–13 → summary", "Remaining lectures: one-page summary each. Key terms → flashcards."),
    ("hist-c06", "History: readings → key arguments", "Every assigned reading: author, main argument, 3 pieces of evidence → flashcards."),
    ("hist-c07", "History: timeline + big-picture one-pager", "One timeline of the whole course + how the topics connect. Then a practice essay plan for one likely question."),
]

# ------------------------------------------------------------------ past-paper / mock queues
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
        ("law-p07", "Law exam AS 2023 Main: write (timed)", "Exam conditions (also in your workbook, part D p. 183)."),
        ("law-p08", "Law exam AS 2023 Main: correct", "Correct with the videos at 1.5x or workbook part G p. 313. Log mistakes."),
        ("law-p09", "Law exam AS 2023 Alternative: write + correct", "Write, then correct at 1.5x."),
        ("law-p10", "Law: Workbook Exemplary Exam 2022 (timed) + correct", "Workbook part D p. 160 under exam conditions, marked statutes only. Correct with part G (p. 302)."),
        ("law-p13", "Law: Workbook cases AS 2021 (timed) + correct", "Workbook p. 129, timed, no solutions until done. Correct with p. 281. Log mistakes."),
        ("law-p14", "Law: Workbook cases AS 2020 (timed) + correct", "Workbook p. 111, timed. Correct with p. 269. Log mistakes."),
        ("law-p15", "Law: Workbook cases AS 2019 (timed) + correct", "Workbook p. 93, timed. Correct with p. 257. Log mistakes."),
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

PP["ba"] = [
    ("ba-m01", "BA MOCK 1 (100 min, exam conditions)", "BA A Mock Exam 1, 100 min, no notes. Part I (70 pts): one case per module (Organization, Strategy, Innovation, Marketing, Crisis Mgmt, Supply Chain), 2 MC + 3 SC each. Part II (30 pts): NORDIC HOME open questions Q7 + Q8, each answered in 3 numbered points, max 1,000 characters. Watch the clock: ~65 min Part I, ~35 min Part II."),
    ("ba-m02", "BA MOCK 1: correct with the model solution + gap list", "Correct with the Mock Exam 1 Model Solution. Every wrong MC/SC → the module + slide/reading it comes from → flashcard. Part II: compare your 3 points with the model answer — did each point name the concept AND apply it to the case?"),
    ("ba-p01", "BA exam AS 2024 (timed) + correct", "Exams by Date → AS 2024, timed, then correct."),
    ("ba-p02", "BA exam AS 2023 (timed) + correct", "Exams by Date → AS 2023, timed, then correct."),
    ("ba-c10", "BA EbT: Part SGMM (iteration)", "Exams by Topic → Part SGMM. Answer first, then check. Mistakes → flashcards."),
    ("ba-c11", "BA EbT: Part Marketing (iteration)", "Exams by Topic → Part Marketing. Answer first, then check."),
    ("ba-m03", "BA MOCK iteration 2: rewrite from scratch", "Rewrite the whole mock without notes in 100 min. Part II: write fresh answers to Q7 + Q8 within 1,000 characters. Compare with attempt 1 + the model solution."),
    ("ba-p03", "BA: readings one-pagers + all BA flashcards", "One page per reading from memory (key arguments), check, then all BA flashcards."),
]
PP["pol"] = [
    ("pol-m01", "PolSci TRIAL EXAM on Canvas (exam conditions)", "Canvas → 11.03 Follow-up (Trial Exam): write it in LockDown Browser (password on the Canvas page), no notes. Do NOT open the explanations PDF yet."),
    ("pol-m02", "PolSci TRIAL EXAM: correct with the explanations", "Correct with 11 Trial Exam_Explanations. Every concept you missed (e.g. Patzelt, polity/policy/politics, Göhler, Popitz, Wilson, Holzer, Green) → re-read the topic + one flashcard with definition AND how to apply it to a case."),
    ("pol-m03", "PolSci TRIAL EXAM iteration 2: case answers from scratch", "Re-answer the open case questions (Spain coal: Wilson, Holzer, Green; Popitz) on paper without notes, then compare with the explanations. Same theories, then apply each to a NEW example of your own."),
    ("pol-p01", "PolSci past/practice exam #1 (timed) + correct", "Most recent PolSci exam (ecoreps Exams by Date or the course page). Timed, then correct."),
    ("pol-m04", "PolSci TRIAL EXAM iteration 3 + weakest topics", "Third attempt at every trial-exam question you missed, then re-do the exercises of your 2 weakest topics."),
    ("pol-p02", "PolSci past exam #2 (timed) + correct", "Next exam, timed, then correct."),
    ("pol-p03", "PolSci: one-pagers from memory + all flashcards", "One page per topic from memory, check, then all PolSci Flashcards."),
]
PP["hist"] = [
    ("hist-p01", "History: past/sample exam #1 (timed) + correct", "Most recent past or sample exam, timed, then check against your summaries. Log gaps."),
    ("hist-p02", "History: past/sample exam #2 (timed) + correct", "Next past/sample exam, timed, then check. Log gaps."),
    ("hist-p03", "History: summaries from memory + all flashcards", "Write each lecture summary from memory, check, then all History flashcards."),
]
QUEUE = {"math": MATH, "micro": MICRO, "law": LAW, "acc": ACC, "pol": POL, "ba": BA, "hist": HIST}
SHORT = {s["id"]: s["short"] for s in SUBJECTS}

# ------------------------------------------------------------------ exams + windows (built backwards)
EXAMS = {"acc": D(2027, 1, 15), "law": D(2027, 1, 20), "ba": D(2027, 1, 26), "micro": D(2027, 1, 28),
         "math": D(2027, 2, 2), "pol": D(2027, 2, 4), "hist": D(2027, 2, 11)}
EXAM_TIME = {"acc": ("09:15", "12:15")}  # the others: time not known yet (check StudentWeb)
PP_START = {"law": D(2027, 1, 1), "acc": D(2027, 1, 4), "ba": D(2027, 1, 8), "micro": D(2027, 1, 10),
            "math": D(2027, 1, 14), "pol": D(2027, 1, 18), "hist": D(2027, 2, 7)}
CONTENT_FROM = {"hist": D(2027, 2, 4)}  # user: History revision starts in February; first free afternoon = PolSci exam day (breaks the 2-3 week past-paper rule, user's choice)
CONTENT_DEADLINE = {s: PP_START[s] - timedelta(days=1) for s in PP_START}
PP_END = {s: EXAMS[s] - timedelta(days=1) for s in EXAMS}
START, END = D(2026, 12, 19), max(EXAMS.values())
WEIGHT = {"acc": 1.2, "law": 1.3, "math": 1.3, "micro": 1.3, "ba": 1.0, "pol": 0.9, "hist": 0.85}
PP_PULL, PP_BASE, PP_EARLY = 3.0, 0.3, 0.12  # nearest exam first; small pull for early past papers once content is done

def extend(s, n):  # more past-paper rounds so every window is full of past papers, never cut
    q = PP[s]; k = len(q) + 1; r = 1
    while len(q) < n:
        if k % 2:
            q.append((f"{s}-x{k:02d}", f"{SHORT[s]}: extra past paper #{r} — unseen or worst exam (timed)",
                      "Pick an exam (or mock) you haven't written yet, or the one you scored worst on. Write it timed without notes, then correct. Log every mistake."))
        else:
            q.append((f"{s}-x{k:02d}", f"{SHORT[s]}: mistake list + weakest topic (#{r})",
                      "Re-do every logged ✗ from the past papers so far, then the material of your weakest topic."))
        r += k % 2 == 0; k += 1
FINAL = {"acc": [x for x in PP["acc"] if x[0] == "acc-p10"][0]}
PP["acc"] = [x for x in PP["acc"] if x[0] != "acc-p10"]
for s in PP:
    extend(s, 60)
for s in EXAMS:
    if s != "acc":
        FINAL[s] = (f"{s}-final", f"{SHORT[s]}: final light review + pack (exam tomorrow)",
                    "Light only: skim your mistake list, formula/one-pagers and flashcards. Check the exam time + room in StudentWeb, pack ID, student card, allowed aids. Early night.")

# ------------------------------------------------------------------ slot templates (cram load)
BIG = [("08:30", "10:30"), ("10:45", "12:45"), ("13:30", "15:30"), ("15:45", "17:45")]  # 19-21 Dec: 4 x 2h
VAC_SLOTS = [("08:00", "10:15"), ("17:00", "19:15")]
# 20 Dec replan: the 10 BA case/touchpoint blocks (+8 vs before) pushed Law past papers from 1 to 6 Jan. User rule: never cut,
# add work instead -> a 3rd vacation session (2 x 1h, local time) on 6 non-holiday days.
VAC_EXTRA = ("12:30", "14:45")
VAC_EXTRA_DAYS = {D(2026, 12, 26), D(2026, 12, 27), D(2026, 12, 28), D(2026, 12, 29), D(2026, 12, 30), D(2027, 1, 2), D(2027, 1, 3)}  # 3 Jan added 20 Dec: Micro exercises 1 re-queued  # local time: each = 2 x 1h with a 15-min break -> 4 x 1h a day
GYM_DAY = [("09:30", "11:30"), ("11:45", "13:45"), ("14:30", "16:30"), ("16:45", "18:45")]  # Mon-Thu: gym 07:00-09:00 from 5 Jan
FRI = [("08:30", "10:30"), ("10:45", "12:45"), ("13:30", "15:30"), ("15:45", "17:45")]
SAT = [("08:30", "10:30"), ("10:45", "12:45"), ("13:00", "15:00"), ("16:00", "18:00")]  # keeps 15:00-16:00 free (German lesson)
SUN = [("08:30", "10:30"), ("10:45", "12:45"), ("13:30", "15:30"), ("15:45", "17:00")]  # last = Catch-up + weekly review
AFTER_EXAM = [("14:30", "16:30"), ("16:45", "18:45")]

PLAN, CUTTABLE, OPTIONAL = {}, set(), []
TRAVEL = {D(2026, 12, 22): "✈️ Flight (11h) — no study blocks"}
OFF_DAYS = {}
TRIP_DAYS = {D(2026, 12, 12), D(2026, 12, 13)}
VAC_FROM, VAC_TO = D(2026, 12, 23), D(2027, 1, 4)
VACATION_DAYS = set()
SLOTS = {}  # day -> list of (start, end, kind)  kind: None = auto, "catchup", "buffer", ("pin", subj, item)
d0 = START
while d0 < END:
    exam_today = [s for s, e in EXAMS.items() if e == d0]
    exam_tomorrow = [s for s, e in EXAMS.items() if e == d0 + timedelta(days=1)]
    if d0 in TRAVEL:
        pass
    elif d0 <= D(2026, 12, 21):
        SLOTS[d0] = [(a, b, None) for a, b in BIG]  # cram days before the flight
    elif VAC_FROM <= d0 <= VAC_TO:
        VACATION_DAYS.add(d0)
        vs = VAC_SLOTS[:1] if d0 == D(2026, 12, 25) else VAC_SLOTS + ([VAC_EXTRA] if d0 in VAC_EXTRA_DAYS else [])  # Christmas: morning only
        SLOTS[d0] = sorted([(a, b, None) for a, b in vs])
    else:
        wd = d0.weekday()
        base = AFTER_EXAM if exam_today else GYM_DAY if wd <= 3 else FRI if wd == 4 else SAT if wd == 5 else SUN
        sl = [(a, b, None) for a, b in base]
        if not exam_today and wd == 6:
            sl[-1] = (sl[-1][0], sl[-1][1], "catchup")
        if exam_tomorrow:
            s = exam_tomorrow[0]
            sl[-1] = (sl[-1][0], sl[-1][1], ("pin", s, FINAL[s]))
        SLOTS[d0] = sl
    d0 += timedelta(days=1)

def mins(a, b):
    h1, m1 = map(int, a.split(":")); h2, m2 = map(int, b.split(":"))
    return (h2 * 60 + m2) - (h1 * 60 + m1)

# --- 20 Dec replan (user): all four 19 Dec blocks done + Micro lecture slides 2 and 3 done ahead (Micro 1-3 done).
# BA slides 2 NOT done yet -> stays in today's 15:45 slot. 19 + 20 Dec stay exactly as they were (pinned);
# everything from 21 Dec is re-planned around the two finished Micro blocks and the new BA case blocks.
PLAN[D(2026, 12, 19)] = [(a, b, s_, "id:" + i) for (a, b), (s_, i) in zip(BIG, [("micro", "micro-s01"), ("law", "law-r01"), ("acc", "acc-s01"), ("ba", "ba-s01")])]
# 20 Dec 12:00 (user): Micro exercises 1 not done this morning (did Micro lecture slides 1-3 instead) -> back into the Micro queue
# (it goes first, so the Micro exercise chain shifts by one). Rest of today re-timed from 12:05; BA slides 2 gets 2.5h.
PLAN[D(2026, 12, 20)] = [("12:05", "14:05", "law", "id:law-b01"), ("14:20", "16:20", "acc", "id:acc-s02"), ("16:35", "19:05", "ba", "id:ba-s02")]
AHEAD = {"micro-s02": "2026-12-19", "micro-s03": "2026-12-19"}  # done before their slot: shown on 19 Dec, untimed
PRE_DONE = {"micro-s01": "2026-12-19", "law-r01": "2026-12-19", "acc-s01": "2026-12-19", "ba-s01": "2026-12-19", **AHEAD}
cq = {k: list(v) for k, v in QUEUE.items()}
PINNED = {k[3:]: None for slots in PLAN.values() for (_, _, _, k) in slots if k.startswith("id:")}
for s_ in cq:
    for x in list(cq[s_]):
        if x[0] in PINNED:
            PINNED[x[0]] = x; cq[s_].remove(x)
AHEAD_ITEMS = {}
for s_ in cq:
    for x in list(cq[s_]):
        if x[0] in AHEAD:
            AHEAD_ITEMS[x[0]] = (s_, x); cq[s_].remove(x)
pq = {k: list(v) for k, v in PP.items()}
pp_used = {k: 0 for k in PP}
last_seen = {}
tasks, days = [], {}

def add(day, task):
    task["date"] = str(day)
    if day in VACATION_DAYS and task.get("start"):
        task["tz"] = "local"
    tasks.append(task)
    days.setdefault(str(day), []).append(task["id"])

def place(day, a, b, subj, item, phase):
    tid, title, desc = item
    extra = " Vacation block = 2 × 1h with a 15-min break in between." if day in VACATION_DAYS else " " + BREAKS
    add(day, {"id": tid, "subj": subj, "kind": "study", "phase": phase, "title": title,
              "desc": desc + extra + " " + FLASH, "start": a, "end": b, "min": mins(a, b),
              **({"cut": True} if tid in CUTTABLE else {})})

def catchup(day, a, b):
    add(day, {"id": f"catchup-{day}", "subj": None, "kind": "catchup", "phase": None, "title": "Catch-up + weekly review",
              "desc": "1) Finish anything overdue (the dashboard's Overdue list). 2) Re-do this week's ✗ mistakes. 3) Tap 'Report to Claude' and paste it into /replan so the plan + calendar get updated.",
              "start": a, "end": b, "min": mins(a, b)})

def buffer(day, a, b):
    add(day, {"id": f"buffer-{day}-{a.replace(':','')}", "subj": None, "kind": "catchup", "phase": None,
              "title": "⏳ Daily buffer: finish what slipped", "desc": "Finish any block that overran or got missed today. Nothing slipped? Flashcards or your weakest topic.",
              "start": a, "end": b, "min": mins(a, b)})

def pick(day, used_today, last):
    best, bs = None, 0
    for s in QUEUE:
        if day >= EXAMS[s]:
            continue
        if day < CONTENT_FROM.get(s, START):
            continue
        if cq[s]:
            ph = "content"
            left = (CONTENT_DEADLINE[s] - day).days + 1
            score = len(cq[s]) / max(0.5, left) * WEIGHT[s]
            if left <= 0:
                score *= 10  # overdue content first
            elif left <= len(cq[s]) + 1:
                score *= 6  # little slack left before the past-paper window: content wins
        elif day < PP_START[s]:
            ph = "pastpaper"  # content done early -> early past papers, low priority
            score = PP_EARLY * WEIGHT[s]
        elif pq[s]:
            ph = "pastpaper"
            left = (PP_END[s] - day).days + 1
            score = (PP_PULL / max(1, left) + PP_BASE) * WEIGHT[s]
            if (day - last_seen.get(s, day)).days >= 2:
                score *= 3  # no subject sits idle for 2+ days inside its past-paper window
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
while day <= END:
    used, last = [], None
    if day in PLAN:
        for (a, b, subj, kind) in PLAN[day]:
            if kind == "c":
                place(day, a, b, subj, cq[subj].pop(0), "content"); used.append(subj); last = subj
            elif kind == "catchup":
                catchup(day, a, b)
            elif kind.startswith("id:"):
                place(day, a, b, subj, PINNED[kind[3:]], "content"); used.append(subj); last = subj
            elif kind == "trip":
                add(day, {"id": f"trip-{day}", "subj": None, "kind": "note", "phase": None, "title": "🧳 Weekend trip — no study",
                          "desc": "Optional: 10 min of Micro Digressions flashcards on the way.", "start": "", "end": "", "min": 0})
            elif kind.startswith("class:"):
                add(day, {"id": f"class-{day}-{a.replace(':','')}", "subj": subj, "kind": "class", "phase": None,
                          "title": kind[6:], "desc": "", "start": a, "end": b, "min": mins(a, b)})
    elif day in SLOTS:
        for (a, b, kind) in SLOTS[day]:
            if kind == "catchup":
                catchup(day, a, b); continue
            if kind == "buffer":
                buffer(day, a, b); continue
            if isinstance(kind, tuple):
                place(day, a, b, kind[1], kind[2], "pastpaper"); last_seen[kind[1]] = day; continue
            p = pick(day, used, last)
            if p is None:
                buffer(day, a, b); continue
            s, ph = p
            if ph == "content":
                place(day, a, b, s, cq[s].pop(0), "content")
            else:
                place(day, a, b, s, pq[s].pop(0), "pastpaper"); pp_used[s] += 1
            used.append(s); last = s; last_seen[s] = day
    elif day in TRAVEL:
        add(day, {"id": f"travel-{day}", "subj": None, "kind": "note", "phase": None, "title": TRAVEL[day],
                  "desc": "Flashcards on the plane count — tick the flashcard task.", "start": "", "end": "", "min": 0})
    for s, e in EXAMS.items():
        if e == day:
            a, b = EXAM_TIME.get(s, ("", ""))
            nm = [x["name"] for x in SUBJECTS if x["id"] == s][0].upper()
            add(day, {"id": f"exam-{s}", "subj": s, "kind": "exam", "phase": None,
                      "title": f"{nm} EXAM" + (f" {a}–{b}" if a else " (check time + room in StudentWeb)"),
                      "desc": "Bring ID, student card, allowed aids." + (" Pass/fail." if s == "acc" else ""), "start": a, "end": b, "min": 0})
    day += timedelta(days=1)

for tid, (s_, x) in AHEAD_ITEMS.items():
    add(D(*map(int, AHEAD[tid].split("-"))), {"id": tid, "subj": s_, "kind": "study", "phase": "content", "title": x[1] + " (done ahead ✓)",
        "desc": x[2], "start": "", "end": "", "min": 105})

# ------------------------------------------------------------------ daily German (routine, not counted in progress)
day = START
while day < END:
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

day = START
while day < END:
    if day in TRIP_DAYS or day in OFF_DAYS:
        day += timedelta(days=1); continue
    recent = studied(day, 3)
    if day.weekday() == 6:
        title, m = "🃏 Weekly flashcard sweep (30 min)", 30
        desc = "Flashcards for EVERY subject still to come: Micro Digressions, Law rules + article chains, Acc booking rules, Math formula sheet, BA readings + terms, PolSci, History. Anything you miss → star it for tomorrow."
    elif day >= D(2027, 1, 1):
        title, m = "🃏 Flashcards: mistake cards + next exam (20 min)", 20
        nxt = min((e, s) for s, e in EXAMS.items() if e > day)[1]
        desc = f"Turn yesterday's past-paper mistakes into flashcards and review all mistake cards. Then 5 min {SHORT[nxt]} (next exam) + 5 min Micro Digressions."
    else:
        names = [SHORT[s] for s in recent if s != "micro"]
        title, m = "🃏 Flashcard review (20 min)", 20
        desc = ("Spaced review of the last 3 days: Micro Digressions (always, 5 min)" + (" + " + ", ".join(names) if names else "")
                + " flashcards (ecoreps + your own BA reading cards). Do it on the train, the plane or right after breakfast.")
    add(day, {"id": f"fc-{day}", "subj": None, "kind": "flash", "phase": None, "title": title, "desc": desc, "start": "", "end": "", "min": m})
    day += timedelta(days=1)

# --- 18 Dec (today, last teaching day): merged in from the Google Calendar (user, 18 Dec).
# The calendar already had 4 study blocks today. Those 4 tasks move here from their v3 slots, and each freed
# slot becomes a Catch-up block, so anything not done today has a place to go (nothing cut).
TODAY = D(2026, 12, 18)
# 18 Dec ~18:00 (user): none of today's 4 blocks got done (only the exercise classes), so they go back to their
# v3 slots, which are free: BA 1 → 19 Dec 15:45, Acc 5+6 → 21 Dec 13:30, PolSci DLU 1 → 11 Jan, DLU 2 → 13 Jan.
# 18:00 (user) offered 2h tonight but prefers rest; not needed (no content late), so nothing moves to tonight.
EARLY = {}
for t in [x for x in tasks if x["id"] in EARLY]:
    od, oa, ob = t["date"], t["start"], t["end"]
    days[od].remove(t["id"])
    add(D(*map(int, od.split("-"))), {"id": f"catchup-{od}-{oa.replace(':','')}", "subj": None, "kind": "catchup", "phase": None,
        "title": "Catch-up: finish what slipped", "desc": "Free slot (its block was done early, on 18 Dec). Finish anything overdue first; nothing overdue → your weakest topic or flashcards.",
        "start": oa, "end": ob, "min": mins(oa, ob)})
    a_, b_ = EARLY[t["id"]]
    t.update(start=a_, end=b_, min=mins(a_, b_))
    tasks.remove(t); add(TODAY, t)
for cid, a_, b_, title in (("class-2026-12-18-micro", "08:15", "10:00", "🏫 Micro exercises (class)"), ("class-2026-12-18-ba", "10:15", "12:00", "🏫 BA exercises (class)")):
    add(TODAY, {"id": cid, "subj": None, "kind": "note", "phase": None, "title": title, "desc": "Class at HSG.", "start": a_, "end": b_, "min": mins(a_, b_)})
add(TODAY, {"id": "de-2026-12-18", "subj": None, "kind": "routine", "phase": None, "title": "🇩🇪 German 30 min (Deutsch A1 app)", "desc": "Daily German.", "start": "", "end": "", "min": 30})
add(TODAY, {"id": "fc-2026-12-18", "subj": None, "kind": "flash", "phase": None, "title": "🃏 Flashcard review (20 min)", "desc": "Flashcards for today's subjects (BA, PolSci, Accounting) + 5 min Micro Digressions.", "start": "", "end": "", "min": 20})

order = {t["id"]: t for t in tasks}
for d_, ids in days.items():
    ids.sort(key=lambda i: (order[i]["start"] != "", order[i]["start"]))

for tid, title, desc in OPTIONAL:
    tasks.append({"id": tid, "subj": tid.split("-")[0], "kind": "study", "phase": "content", "title": title,
                  "desc": desc + " " + BREAKS + " " + FLASH, "start": "", "end": "", "min": 90, "date": "", "extra": True})
left = {k: [x[0] for x in v] for k, v in cq.items() if v}
assert not left, f"content not scheduled: {left}"
ids = [t["id"] for t in tasks]
assert len(ids) == len(set(ids)), "duplicate task ids"
last_content = {s: max(t["date"] for t in tasks if t["subj"] == s and t["phase"] == "content" and t["date"]) for s in QUEUE}
late = {s: d for s, d in last_content.items() if d > str(CONTENT_DEADLINE[s])}

plan = {
    "version": "2026-12-20.2",
    "replannedOn": "2026-12-20",
    "preDone": PRE_DONE,  # app: drop in-browser moves made under an older plan
    "start": str(TODAY), "ppStart": {s: str(v) for s, v in PP_START.items()}, "examDay": str(END), "end": str(END),
    "exams": {s: str(v) for s, v in EXAMS.items()}, "ppEndBy": {s: str(v) for s, v in PP_END.items()},
    "contentDeadline": {s: str(v) for s, v in CONTENT_DEADLINE.items()}, "ppEnd": str(END - timedelta(days=1)),
    "vacation": [str(VAC_FROM), str(VAC_TO)],
    "pinned": [FINAL[s][0] for s in FINAL],
    "subjects": SUBJECTS,
    "tasks": tasks, "days": days,
    "afterExam": {},
    "notes": [
        "Plan v2 (18 Dec), from your status update and built backwards from the exams: Acc 15 Jan, Law 20 Jan, BA 26 Jan, Micro 28 Jan, Math 2 Feb, PolSci 4 Feb, History 11 Feb.",
        "Real past papers start: Law 1 Jan (workbook = old exam cases from 19 Dec), Acc 4 Jan, BA 8 Jan (BA mock), Micro 10 Jan, Math 16 Jan (its Exams by Topic from 5 Jan are already exam questions), PolSci 18 Jan (Canvas trial exam), History 6 Feb.",
        "Cram: 19–21 Dec = 4 × 2h. 22 Dec = flight. Vacation 23 Dec → 4 Jan: 4 × 1h a day as 2 sessions of 2 × 1h (local time), Christmas morning only. From 5 Jan: gym Mon–Thu 07–09, then 4 × 2h blocks.",
        "Micro = 8 lecture slide decks + 8 exercise slide sets. Law = brief slide review before each workbook part. History starts in February (from the PolSci exam afternoon, 4 Feb): placeholders until you say what material exists.",
        "Day before every exam: final light review. Exam day: 2 afternoon blocks for the next exam. Sunday = Catch-up + weekly review.",
    ],
}
out = Path(__file__).resolve().parent.parent / "data" / "plan.js"
out.write_text("window.PLAN = " + json.dumps(plan, ensure_ascii=False, indent=0) + ";\n")
print("tasks", len(tasks))
print("content ends:", last_content)
print("LATE content:", late)
print("pp scheduled:", pp_used)
print("auto buffers:", [t["date"] for t in tasks if t["id"].startswith("buffer") and t["start"] not in ("17:45", "16:45")])
