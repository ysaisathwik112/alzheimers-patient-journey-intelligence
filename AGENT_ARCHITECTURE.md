# Agent architecture

Built with LangGraph. These are deterministic steps, **not LLM agents**. The diagram is in SYSTEM_ARCHITECTURE.md.

| Step | Tool recorded | Does |
|---|---|---|
| supervisor | select_plan | Maps the operation to analysts |
| timeline | load_and_validate_assessments | Loads records and reviews, flags problems |
| cognitive | filter_changes | MMSE, MoCA, ADAS-Cog, CDR changes |
| functional | filter_changes | ADL and IADL changes |
| report | not logged | Checks cited record IDs; sets completed, needs_review or failed |

| Operation | Analysts |
|---|---|
| summary | cognitive and functional |
| cognitive | cognitive |
| functional | functional |
| validate | none |

The API checks patient permission before the workflow starts. Document, MRI, prediction and retrieval features are ordinary API routes, not workflow agents. Not built: LLM planning, approval pauses, checkpoints, live events.

## Auto requests
The `auto` operation takes a short request. With `GEMINI_API_KEY` and `GEMINI_MODEL` set, Gemini picks analysts from a fixed list (only the request text is sent); otherwise keyword rules do. The result records which planner was used. Tested with a stand-in model only.

**imaging** operation: cognitive and functional analysts run alongside the imaging step, which checks picture quality, measures brightness-based shares and symmetry, and reads findings stated in report text. It does not classify disease from pixels.
