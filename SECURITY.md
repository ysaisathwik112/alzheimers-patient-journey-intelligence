# Security

**Not ready for real patient data.**

## In place
- Operator-managed viewer and clinician accounts; disabled accounts are refused at once. AI answers need recorded consent.
- Sign-in limit: 5 failures per account and address, 50 per address, in 15 minutes (HTTP 429). Sign-ins and patient-list views are audited.
- Passwords hashed with scrypt; one-hour signed tokens, held in browser memory.
- Patient permission checked on patient routes; unauthorized patients return 404.
- Review and fact decisions also require the clinician role.
- Upload size limits, bounded gzip reading, duplicate detection.
- AI answers: synthetic-flagged patients only; the model has no tools; claims without a valid source number are dropped.

## Gaps
- The limiter is in memory and per process. Behind a proxy all users share one address, so others can block the demo account and many failures can block everyone for 15 minutes.
- No token revocation: a password change does not end existing sessions. Accounts are managed from the command line only.
- The audit log has no viewer, retention rule or tamper protection, and unknown usernames are recorded as user 0.
- The database is not encrypted by the app. Scan files are encrypted only when `STORAGE_KEY` is set. TLS depends on the host.
- Upload size is checked after the server has received the file.
- No security headers, malware scanning, enforced research consent or retention rules.
- `/docs` is public.
- Document text sent to Gemini is not de-identified. The synthetic flag does not check what was uploaded.
- MRI scans are not checked for facial features.
- Model files are pickles: load only ones you trained.
- Prompt injection can still distort an AI answer.
- India's DPDP Act and institutional requirements have not been assessed.
