# Database schema

Generated from `backend/app/models.py`.

## audit_logs

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| at | DATETIME |  |
| user_id | INTEGER |  |
| action | VARCHAR |  |
| patient_id | INTEGER | optional |
| allowed | BOOLEAN |  |

## auth_codes

| Column | Type | Notes |
|---|---|---|
| username | VARCHAR | primary key |
| digest | VARCHAR |  |
| expires | DOUBLE |  |
| tries | INTEGER |  |

## patients

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| code | VARCHAR | unique |
| birth_date | DATE |  |
| synthetic | BOOLEAN |  |

## users

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| username | VARCHAR | unique |
| password_hash | VARCHAR |  |

## accounts

| Column | Type | Notes |
|---|---|---|
| user_id | INTEGER | primary key, references users.id |
| via | VARCHAR |  |

## agent_runs

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| user_id | INTEGER | references users.id |
| patient_id | INTEGER | references patients.id |
| operation | VARCHAR |  |
| status | VARCHAR |  |
| result | JSON |  |
| at | DATETIME |  |

## assessments

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| patient_id | INTEGER | references patients.id |
| instrument | VARCHAR |  |
| version | VARCHAR |  |
| score | DOUBLE |  |
| administered | DATE |  |
| source | VARCHAR |  |
| status | VARCHAR |  |

## clinicians

| Column | Type | Notes |
|---|---|---|
| user_id | INTEGER | primary key, references users.id |

## consents

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| patient_id | INTEGER | references patients.id |
| purpose | VARCHAR |  |
| granted | BOOLEAN |  |
| note | VARCHAR |  |
| user_id | INTEGER | references users.id |
| at | DATETIME |  |

## documents

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| patient_id | INTEGER | references patients.id |
| user_id | INTEGER | references users.id |
| filename | VARCHAR |  |
| sha256 | VARCHAR |  |
| content | BLOB |  |
| at | DATETIME |  |

## knowledge_sources

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| title | VARCHAR |  |
| reference | VARCHAR |  |
| permission | VARCHAR |  |
| filename | VARCHAR |  |
| sha256 | VARCHAR | unique |
| content | BLOB |  |
| user_id | INTEGER | references users.id |
| at | DATETIME |  |

## medications

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| patient_id | INTEGER | references patients.id |
| name | VARCHAR |  |
| start | DATE |  |
| end | DATE | optional |
| origin | VARCHAR |  |

## model_predictions

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| patient_id | INTEGER | references patients.id |
| user_id | INTEGER | references users.id |
| model_sha256 | VARCHAR |  |
| inputs | JSON |  |
| score | DOUBLE |  |
| at | DATETIME |  |

## mri_scans

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| patient_id | INTEGER | references patients.id |
| user_id | INTEGER | references users.id |
| scan_date | DATE |  |
| sha256 | VARCHAR |  |
| qc | JSON |  |
| at | DATETIME |  |

## patient_permissions

| Column | Type | Notes |
|---|---|---|
| user_id | INTEGER | primary key, references users.id |
| patient_id | INTEGER | primary key, references patients.id |

## visits

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| patient_id | INTEGER | references patients.id |
| on | DATE |  |
| note | VARCHAR |  |
| origin | VARCHAR |  |

## agent_events

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| run_id | INTEGER | references agent_runs.id |
| agent | VARCHAR |  |
| tool | VARCHAR |  |
| status | VARCHAR |  |
| attempts | INTEGER |  |
| duration_ms | DOUBLE |  |
| evidence | JSON |  |

## extracted_facts

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| document_id | INTEGER | references documents.id |
| instrument | VARCHAR |  |
| version | VARCHAR |  |
| score | DOUBLE |  |
| administered | DATE |  |
| line | INTEGER |  |
| snippet | VARCHAR |  |
| status | VARCHAR |  |
| reviewed_by | INTEGER | references users.id, optional |

## review_logs

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| assessment_id | INTEGER | references assessments.id |
| user_id | INTEGER | references users.id |
| decision | VARCHAR |  |
| reason | VARCHAR |  |
| at | DATETIME |  |
