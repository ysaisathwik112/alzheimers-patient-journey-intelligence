# API

Generated from the app. Full request schemas are at `/docs` while it runs.

All `/api/v1` routes except the token route need `Authorization: Bearer TOKEN`.

    curl -X POST localhost:7860/api/v1/auth/token -H 'Content-Type: application/json' -d '{"username":"demo","password":"YOUR_PASSWORD"}'
    curl localhost:7860/api/v1/patients -H "Authorization: Bearer $TOKEN"

| Method | Path |
|---|---|
| GET | `/health` |
| POST | `/api/v1/auth/token` |
| GET | `/api/v1/patients` |
| GET | `/api/v1/patients/{pid}/journey` |
| POST | `/api/v1/patients/{pid}/agent-runs` |
| GET | `/api/v1/agent-runs/{run_id}` |
| POST | `/api/v1/patients/{pid}/assessments/{aid}/reviews` |
| GET | `/api/v1/patients/{pid}/assessments/{aid}/reviews` |
| POST | `/api/v1/patients/{pid}/documents` |
| GET | `/api/v1/patients/{pid}/search` |
| POST | `/api/v1/patients/{pid}/ask` |
| GET | `/api/v1/patients/{pid}/facts` |
| POST | `/api/v1/patients/{pid}/facts/{fid}` |
| POST | `/api/v1/patients/{pid}/estimate` |
| POST | `/api/v1/patients/{pid}/scans` |
| GET | `/api/v1/patients/{pid}/scans` |
| POST | `/api/v1/patients/{pid}/scans/dicom` |
| GET | `/api/v1/patients/{pid}/scans/{sid}/preview` |
| POST | `/api/v1/library` |
| DELETE | `/api/v1/library/{source_id}` |
| GET | `/api/v1/library/search` |
| GET | `/api/v1/dashboard` |
| GET | `/api/v1/patients/{pid}/report` |
| GET | `/api/v1/patients/{pid}/history` |
| POST | `/api/v1/patients/{pid}/visits` |
| POST | `/api/v1/patients/{pid}/medications` |
| POST | `/api/v1/auth/password` |
| GET | `/api/v1/patients/{pid}/consents` |
| POST | `/api/v1/patients/{pid}/consents` |
| GET | `/api/v1/auth/config` |
| POST | `/api/v1/auth/code` |
| POST | `/api/v1/auth/register` |
| POST | `/api/v1/auth/reset` |
| POST | `/api/v1/auth/google` |

Common errors: 401 not signed in, 403 role or record restriction, 404 not found or no access, 409 duplicate or already reviewed, 413 too large, 429 too many attempts, 422 invalid input, 502 model failure, 503 feature not configured.
