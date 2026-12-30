# Demo guide (about 5 minutes, synthetic data)

Setup: follow README "Run", then `python -m app.grant_clinician APJI` in `backend`.

1. Sign in as `APJI` and find and open **SYN-0029**. It has a seeded out-of-range score, shown in gold and in the records table.
2. Run the **summary** agent workflow and show the logged steps and "needs review" result.
3. In Records, reject the flagged score with a reason. Run the workflow again.
4. Save a text file containing `2025-03-05 MMSE: 22` and upload it under Documents. Accept the proposed score.
5. Search documents for `MMSE` and point out the file and line.
6. Open **3D Brain Viewer** (run `scripts/build_brain.py` before building the frontend). Say that it is generic anatomy.

Optional, if configured: **Ask AI** (Gemini key, after recording external AI consent) and the OASIS research estimate.

**Say this to reviewers:** this is a partial research prototype; the agent steps are rule-based; MRI is intake, preview and picture-quality checks only; synthetic results say nothing about disease.

`e2e/test_demo.py` clicks through these steps in Chromium. The research estimate and real Gemini answers are not covered.
