# HSG Exams Tracker

Static progress + on-track dashboard (Math, Micro, Private Law, Accounting, Political Science, Business Administration) from 10 Dec 2026 to the Accounting exam on 15 Jan 2027.
No build step; progress lives in the browser's localStorage (key `hsgTracker:v1`).

- **Plan source:** `tools/build_plan.py` → `data/plan.js`. Task ids are stable (ticks are stored by id).
- **That's all for today:** confirm what you did; unticked study blocks get rescheduled. Days you don't close are closed automatically the next time the app opens.
- **Rescheduling:** a missed block goes between its neighbours (Catch-up block first, then the lightest day with room) before the subject's deadline. If there is no room, that subject's queue shifts one slot later in order and the overflow gets the lightest free day.
- **Report to Claude** (Log tab) lists ticks, off-plan work and every rescheduled block so the calendar can be synced.
- After edits bump `?v=N` in `index.html`. `?today=YYYY-MM-DD` simulates another date.
