# System architecture (as built)

```mermaid
flowchart LR
  UI[React app] -->|Bearer token| API[FastAPI /api/v1]
  API --> ACL{Patient permission}
  ACL --> DB[(SQLite; PostgreSQL untested)]
  ACL --> AG[LangGraph workflow]
  ACL --> DOC[Documents, search, RAG]
  ACL --> MRI[NIfTI checks]
  MRI --> FS[(Local disk)]
  DOC -.optional.-> LLM[Gemini API]
  API -.optional.-> ML[OASIS logistic model file]
```

One process serves the API and the built frontend on port 7860. All work runs during the request: there is no queue, Redis, Qdrant or object storage.

## Agent workflow

```mermaid
flowchart LR
  S[supervisor] --> T[timeline]
  T --> C[cognitive]
  T --> F[functional]
  C --> R[report]
  F --> R
```

The supervisor picks analysts from the requested operation by rule; no LLM plans. Each step gets two attempts, except the report step. Events are stored after the run; there are no checkpoints, resume or live stream.

## Data rules
- Scores are compared only within one instrument and version.
- Original assessments are not edited. Reviews are separate rows and the latest applies.
- Extracted document scores enter the record only after clinician acceptance.
