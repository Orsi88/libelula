# Libélula: logical data model (MVP)

**Status:** approved on 2026-11-24 as the implementation basis (decisions P1–P8 in section 6).
**Level:** logical, with PostgreSQL types (engine fixed by the spec, version not defined). DDL and Alembic migrations come after approval.
**Source:** Functional and Architectural Specification v1.1 (project document, not in this repository), mainly §3–§12, §14 (conceptual model) and §15–§17 (rules and requirements).

**How to read the labels:**

- **spec**: the rule is written in the specification. The id or section is cited.
- **proposed**: a technical choice that the spec allows (§25), made here to implement a spec rule. It is open for review.
- **decided P#**: a business decision the spec does not make, taken by the team. It is listed in section 6.

---

## 1. Conventions

| Topic | Rule | Basis |
|---|---|---|
| Primary keys | `uuid` in every table | spec, RNF-DATA-01 |
| Dates and times | `timestamptz`, stored in UTC and shown in the project's time zone | spec, RNF-DATA-02, RN-IMG-13 |
| States | `text` + `CHECK`, no native `ENUM` | spec, RNF-MNT-04 |
| `jsonb` | Only for EXIF, model parameters and metrics, and audit before/after | spec, RNF-DATA-03 |
| Binaries | Kept in MinIO. The database stores only the object key. | spec, RNF-DATA-04 |
| Deletion | No physical delete of anything with history. Every FK is `ON DELETE RESTRICT`. Inactivation is a status. | spec, §1.3, RN-ORG-05, RN-PRJ-18 |
| History | Links that change over time (membership, team, allocation, collection) are rows with start and end. Changing one closes the current row and opens a new one. | spec, RN-DEV-10, RN-COL-05, §14 |
| Names | Tables in `snake_case`. `user` is reserved in PostgreSQL, so the table is `app_user`. | proposed |

---

## 2. Diagrams

### 2.1 Access, projects, reports and audit

```mermaid
erDiagram
    ORGANIZATION ||--o{ ORGANIZATION_MEMBERSHIP : "has members"
    APP_USER ||--o{ ORGANIZATION_MEMBERSHIP : "belongs through"
    ORGANIZATION ||--o{ PROJECT : "owns"
    PROJECT ||--|{ PROJECT_MEMBER : "has team"
    APP_USER ||--o{ PROJECT_MEMBER : "acts in"
    APP_USER ||--o{ USER_SESSION : "opens"
    APP_USER ||--o{ PASSWORD_RESET_TOKEN : "requests"
    PROJECT ||--o{ REPORT_EMISSION : "has emissions"
    APP_USER ||--o{ REPORT_EMISSION : "issues"
    APP_USER |o--o{ AUDIT_EVENT : "acts in"

    ORGANIZATION {
        uuid id PK
        text name
        text status "ACTIVE | INACTIVE"
    }
    APP_USER {
        uuid id PK
        text email UK "global"
        bool is_admin
        text status "ACTIVE | INACTIVE"
    }
    ORGANIZATION_MEMBERSHIP {
        uuid id PK
        uuid organization_id FK
        uuid user_id FK
        timestamptz ended_at "null = current"
    }
    PROJECT {
        uuid id PK
        uuid organization_id FK
        text timezone
        text status "ACTIVE | ARCHIVED | COMPLETED | CANCELLED"
    }
    PROJECT_MEMBER {
        uuid id PK
        uuid project_id FK
        uuid user_id FK
        text role "RESPONSAVEL | VISUALIZADOR"
        timestamptz ended_at "null = current"
    }
    USER_SESSION {
        uuid id PK
        uuid user_id FK
        text refresh_token_hash UK
    }
    PASSWORD_RESET_TOKEN {
        uuid id PK
        uuid user_id FK
        text token_hash UK
    }
    REPORT_EMISSION {
        uuid id PK
        text code UK "REL-AAAA-NNNNNN"
        uuid project_id FK
    }
    AUDIT_EVENT {
        uuid id PK
        text action
        text entity_type
        uuid entity_id
    }
```

*Figure 1. Who can access what, plus the two records every project accumulates: report emissions and audit events. `AUDIT_EVENT` also points to organization, project and device (see the dictionary); those lines are left out to keep the drawing readable.*

### 2.2 Devices, collection, images, AI and occurrences

```mermaid
erDiagram
    ORGANIZATION ||--o{ DEVICE : "inventories"
    DEVICE ||--o{ DEVICE_ALLOCATION : "is allocated through"
    PROJECT ||--o{ DEVICE_ALLOCATION : "receives"
    PROJECT ||--o{ COLLECTION_CONFIG_VERSION : "versions schedule"
    PROJECT ||--o{ IMAGE : "receives"
    DEVICE |o--o{ IMAGE : "captures"
    DEVICE_ALLOCATION |o--o{ IMAGE : "in force at capture"
    IMAGE ||--o{ ANALYSIS : "is analyzed by"
    MODEL ||--|{ MODEL_VERSION : "has versions"
    MODEL_VERSION ||--o{ ANALYSIS : "produces"
    IMAGE ||--o| OCCURRENCE : "originates"
    ANALYSIS ||--o| OCCURRENCE : "triggers"
    OCCURRENCE ||--o{ OCCURRENCE_REVIEW : "is reviewed by"

    DEVICE {
        uuid id PK
        uuid organization_id FK
        text code UK "per organization"
        text type "HELMET_CAMERA | MOBILE_TEST"
    }
    DEVICE_ALLOCATION {
        uuid id PK
        uuid device_id FK
        uuid project_id FK
        bool follow_project_collection_config
        timestamptz deallocated_at "null = active"
    }
    COLLECTION_CONFIG_VERSION {
        uuid id PK
        uuid project_id FK
        int interval_seconds
        timestamptz valid_to "null = in force"
    }
    IMAGE {
        uuid id PK
        uuid project_id FK
        text origin "AUTOMATIC_DEVICE | APP_CAPTURE | UPLOAD"
        text sha256 UK "per project"
        text storage_status "TEMPORARY | PERMANENT | DELETED"
    }
    MODEL {
        uuid id PK
        text name UK
    }
    MODEL_VERSION {
        uuid id PK
        uuid model_id FK
        numeric threshold
        bool is_active "one global"
    }
    ANALYSIS {
        uuid id PK
        uuid image_id FK
        uuid model_version_id FK
        bool is_possible_anomaly
    }
    OCCURRENCE {
        uuid id PK
        uuid image_id FK
        uuid origin_analysis_id FK
        text status
    }
    OCCURRENCE_REVIEW {
        uuid id PK
        uuid occurrence_id FK
        int sequence
        text justification
    }
```

*Figure 2. How an image moves through the system: it gets in (device, PWA or upload), receives one or more analyses and, when an analysis says possible anomaly, becomes an occurrence with append-only human reviews. `IMAGE ||--o| OCCURRENCE`: one occurrence per image (decided P1).*

---

## 3. Data dictionary

Null column: **N** means `NOT NULL`, **Y** means nullable.

### 3.1 `organization`

| Column | Type | Null | Rule | Basis |
|---|---|---|---|---|
| `id` | uuid | N | PK | spec |
| `name` | text | N | | spec §3.1 |
| `status` | text | N | `CHECK IN ('ACTIVE','INACTIVE')`. Reactivating it does not change its projects. | spec RN-ORG-05/08 |
| `created_at`, `updated_at` | timestamptz | N | | proposed |

### 3.2 `app_user`

| Column | Type | Null | Rule | Basis |
|---|---|---|---|---|
| `id` | uuid | N | PK | spec |
| `email` | text | N | Unique across the whole system. Stored lowercase; unique index on `lower(email)`. | spec RN-ORG-09 · lowercase proposed |
| `name` | text | N | Display name for authorship (reviews, emissions) | decided P7 |
| `password_hash` | text | N | Hash only, never plain text | spec RNF-SEC-04 |
| `must_change_password` | bool | N | `true` while the temporary password is in use | spec RN-AUTH-02 |
| `is_admin` | bool | N | Global ADMIN profile. The last active Admin cannot lose it; the backend enforces this inside a transaction. | spec RN-ORG-15/16 |
| `status` | text | N | `CHECK IN ('ACTIVE','INACTIVE')`. An inactive user loses access even with a valid token. | spec RN-ORG-12 |
| `failed_login_count` | int | N | `>= 0`. Reset to zero after a successful login. | spec RN-AUTH-05/06 |
| `locked_until` | timestamptz | Y | Set to now + 15 min after the 5th consecutive failure | spec RN-AUTH-05 |
| `created_at`, `updated_at` | timestamptz | N | | proposed |

### 3.3 `organization_membership`

| Column | Type | Null | Rule | Basis |
|---|---|---|---|---|
| `id` | uuid | N | PK | spec |
| `organization_id`, `user_id` | uuid | N | FK. At most one current link per pair: partial `UNIQUE (organization_id, user_id) WHERE ended_at IS NULL`. | spec §14 "history with state/validity" |
| `started_at`, `started_by` | timestamptz, uuid | N | `started_by` → `app_user` (an Admin) | spec RN-ORG-04 |
| `ended_at`, `ended_by` | timestamptz, uuid | Y | `CHECK (ended_at >= started_at)` | spec RN-ORG-04 |

### 3.4 `user_session` and `password_reset_token` (proposed)

The spec defines how these behave but does not list them as entities. They are needed for logout (RN-AUTH-10) and for recovery by token (RF-AUTH-07).

| Table | Columns | Rule |
|---|---|---|
| `user_session` | `id`, `user_id` FK, `refresh_token_hash` UK, `created_at`, `expires_at` (= created + 7 days), `revoked_at` Y | Logout sets `revoked_at`. The 30-minute access token is not stored. |
| `password_reset_token` | `id`, `user_id` FK, `token_hash` UK, `created_at`, `expires_at`, `used_at` Y | Single use. Token lifetime: decided P6. |

### 3.5 `project`

| Column | Type | Null | Rule | Basis |
|---|---|---|---|---|
| `id` | uuid | N | PK. Also `UNIQUE (organization_id, id)`, used by the tenancy FKs in 3.7. | spec · composite decided P8 |
| `organization_id` | uuid | N | FK. Never changes. | spec RN-PRJ-01 |
| `name` | text | N | | spec §4.1 |
| `timezone` | text | N | IANA name (e.g. `America/Sao_Paulo`), validated by the backend | spec RN-PRJ-02 |
| `status` | text | N | `CHECK IN ('ACTIVE','ARCHIVED','COMPLETED','CANCELLED')`. Allowed transitions are enforced in the backend. | spec RN-PRJ-11/13 |
| `created_at`, `created_by` | timestamptz, uuid | N | `created_by` is an Admin | spec RN-PRJ-01 |
| `status_changed_at` | timestamptz | N | | proposed |

### 3.6 `project_member`

| Column | Type | Null | Rule | Basis |
|---|---|---|---|---|
| `id` | uuid | N | PK | spec |
| `project_id`, `user_id` | uuid | N | FK. Partial `UNIQUE (project_id, user_id) WHERE ended_at IS NULL` gives one effective role per user in a project. | spec RN-PRJ-06 |
| `role` | text | N | `CHECK IN ('RESPONSAVEL','VISUALIZADOR')`. Changing a role closes the row and opens a new one. | spec · new row proposed |
| `started_at`, `started_by` | timestamptz, uuid | N | | spec §14 |
| `ended_at`, `ended_by` | timestamptz, uuid | Y | | spec §14 |

"At least one active Responsável" (RN-PRJ-03/04/05) and "only users linked to the organization" (RN-PRJ-08) involve other rows, so a CHECK cannot express them. The backend enforces both in the same transaction.

### 3.7 `device`

| Column | Type | Null | Rule | Basis |
|---|---|---|---|---|
| `id` | uuid | N | PK. Also `UNIQUE (organization_id, id)`. | spec · composite proposed |
| `organization_id` | uuid | N | FK. No permanent `project_id`. | spec RN-DEV-01 |
| `code` | text | N | `UNIQUE (organization_id, code)` | spec §14.1 |
| `name` | text | Y | Free label | proposed |
| `type` | text | N | `CHECK IN ('HELMET_CAMERA','MOBILE_TEST')` | spec RN-DEV-03 |
| `registration_status` | text | N | `CHECK IN ('ACTIVE','INACTIVE')` | spec RN-DEV-04 |
| `operational_status` | text | N | `CHECK IN ('OPERATIONAL','MAINTENANCE','UNAVAILABLE')`. `UNAVAILABLE` requires technical evidence. | spec RN-DEV-04/13 · evidence decided P2 |
| `credential_hash` | text | Y | Hash of the API secret. Regenerating replaces it, which invalidates the old one. | spec RN-DEV-17/19 |
| `credential_issued_at`, `credential_revoked_at` | timestamptz | Y | Inactivating the device sets `credential_revoked_at` | spec RN-DEV-15 |
| `last_seen_at` | timestamptz | Y | Updated by every heartbeat or image from the device. The evidence that allows `UNAVAILABLE`; with no recent value the UI shows "Expected collection not identified". | decided P2 · spec RN-DEV-13/14 |
| `created_at`, `updated_at` | timestamptz | N | | proposed |

The allocation state (Available / Allocated) is **not stored**. It is derived from whether an active `device_allocation` row exists, so the two can never disagree. *(proposed)*

### 3.8 `device_allocation`

| Column | Type | Null | Rule | Basis |
|---|---|---|---|---|
| `id` | uuid | N | PK. Also `UNIQUE (id, device_id, project_id)` for the FK from `image`. | spec · composite proposed |
| `organization_id` | uuid | N | Copy of the organization, used to make device and project match | decided P8 |
| `device_id` | uuid | N | `FK (organization_id, device_id) → device (organization_id, id)` | spec RN-DEV-06, RNF-SEC-08 |
| `project_id` | uuid | N | `FK (organization_id, project_id) → project (organization_id, id)` | spec RN-DEV-06 |
| `follow_project_collection_config` | bool | N | `false` = allocated without automatic schedule | spec RN-COL-08/09 |
| `allocated_at`, `allocated_by` | timestamptz, uuid | N | | spec §5.2 |
| `deallocated_at` | timestamptz | Y | Partial `UNIQUE (device_id) WHERE deallocated_at IS NULL` gives at most one active allocation | spec RN-DEV-05 |
| `deallocated_by` | uuid | Y | Null when the system closes it (project closed, device inactivated) | proposed |
| `end_reason` | text | Y | `CHECK IN ('RELEASED','TRANSFERRED','DEVICE_INACTIVATED','PROJECT_CLOSED')` | proposed, from RN-DEV-10/15, RF-PRJ-09 |

### 3.9 `collection_config_version`

| Column | Type | Null | Rule | Basis |
|---|---|---|---|---|
| `id` | uuid | N | PK | spec |
| `project_id` | uuid | N | FK. Partial `UNIQUE (project_id) WHERE valid_to IS NULL` gives one version in force. | spec RN-COL-05 |
| `days_of_week` | smallint[] | N | Not empty; values 1–7 (ISO, 1 = Monday) | spec RN-COL-03 · encoding proposed |
| `window_start`, `window_end` | time | N | Local time in the project's time zone. `CHECK (window_start < window_end)`. | spec RN-COL-04 · no midnight crossing, decided P4 |
| `interval_seconds` | int | N | `CHECK IN (10, 30, 60, 300, 600, 1800)` | spec RN-COL-02 |
| `valid_from` | timestamptz | N | | spec RN-COL-05 |
| `valid_to` | timestamptz | Y | Set when a new version replaces this one | spec RNF-TRC-04 |
| `created_by`, `created_at` | uuid, timestamptz | N | | spec RN-COL-06/07 |

### 3.10 `image`

| Column | Type | Null | Rule | Basis |
|---|---|---|---|---|
| `id` | uuid | N | PK. The row stays after the temporary binary is deleted. | spec RN-STO-03 |
| `organization_id`, `project_id` | uuid | N | FK. Both are required context. | spec §14.2 |
| `origin` | text | N | `CHECK IN ('AUTOMATIC_DEVICE','APP_CAPTURE','UPLOAD')` | spec RN-IMG-01 |
| `device_id`, `allocation_id` | uuid | Y | Required when `origin = AUTOMATIC_DEVICE`, null otherwise (CHECK). `FK (allocation_id, device_id, project_id) → device_allocation` guarantees the allocation belongs to this device and project. | spec RN-IMG-02, RNF-TRC-02 · composite FK proposed |
| `captured_by` | uuid | Y | Required for `APP_CAPTURE` (CHECK) | spec §7 |
| `uploaded_by` | uuid | Y | Required for `UPLOAD` (CHECK) | spec §7 |
| `captured_at` | timestamptz | Y | Null = "Not tracked". Never filled from the upload time. | spec RN-IMG-08/10 |
| `received_at` | timestamptz | N | Arrival at the backend | spec RN-IMG-12/14 |
| `processed_at` | timestamptz | Y | | spec RN-IMG-14 |
| `latitude`, `longitude` | numeric(9,6) | Y | Both filled or both null (CHECK) | spec RN-IMG-15 |
| `location_accuracy_m` | numeric | Y | | spec RN-IMG-15 |
| `exif_metadata` | jsonb | Y | Shown as "provided by the file" | spec RN-IMG-09 |
| `sha256` | char(64) | N | `UNIQUE (project_id, sha256)`. Kept after the binary is deleted, so deduplication still works. | spec RN-IMG-16/20 |
| `mime_type` | text | N | `CHECK IN ('image/jpeg','image/png')` | spec RN-IMG-04/05 |
| `size_bytes` | bigint | N | `<= 20 MB` checked on upload | spec RN-IMG-06 |
| `original_filename` | text | Y | For the batch summary and display | proposed |
| `storage_key` | text | Y | MinIO key. Null only when `storage_status = 'DELETED'` (CHECK). | spec §14.2 |
| `storage_status` | text | N | `CHECK IN ('TEMPORARY','PERMANENT','DELETED')` | spec §14.2 |
| `processing_status` | text | N | `CHECK IN ('RECEIVED','QUEUED','PROCESSING','PROCESSED','FAILED')` | spec names the field · values proposed |

When a deleted negative is sent again on purpose (RN-AI-16), the same `image` row gets a new `storage_key`; no second row is created, which `UNIQUE (project_id, sha256)` would block anyway. *(proposed)*

### 3.11 `model` and `model_version`

| Column | Type | Null | Rule | Basis |
|---|---|---|---|---|
| `model.id` | uuid | N | PK | spec |
| `model.name` | text | N | UK | proposed |
| `model.task` | text | N | e.g. `CLASSIFICATION`. Nothing is hard-coded as `isCracked`. | spec §2 Extensibility |
| `model_version.id` | uuid | N | PK | spec |
| `model_id` | uuid | N | FK. `UNIQUE (model_id, version_label)`. | spec §14 |
| `version_label` | text | N | e.g. `v1` | spec §9.2 |
| `variant` | text | N | Exact YOLO variant (e.g. `yolo11n-cls`) | spec RN-AI-04 |
| `labels` | jsonb | N | Classes the model outputs | proposed |
| `positive_label` | text | N | The class that counts as possible anomaly (e.g. `crack`) | proposed |
| `threshold` | numeric(4,3) | N | `CHECK (threshold > 0 AND threshold < 1)`. Only Admin sets it, on registration. | spec RN-AI-08/09 |
| `weights_key` | text | N | Key in `libelula-models` | spec RNF-SCI-04 |
| `metrics` | jsonb | N | Precision, Recall, F1, confusion matrix, Accuracy | spec RNF-SCI-02 |
| `training_metadata` | jsonb | N | Dataset, split, balancing strategy | spec RNF-SCI-01 |
| `is_active` | bool | N | Partial `UNIQUE (is_active) WHERE is_active` gives one active version globally | spec RN-AI-05 |
| `registered_by`, `registered_at` | uuid, timestamptz | N | Admin | spec RN-AI-06 |
| `activated_at` | timestamptz | Y | Activation history is kept in `audit_event` | proposed |

A registered version is immutable; only `is_active` and `activated_at` change. The notebook's `libelula_metrics.json` already fills `metrics`, `threshold` and `training_metadata`.

### 3.12 `analysis`

| Column | Type | Null | Rule | Basis |
|---|---|---|---|---|
| `id` | uuid | N | PK. Never updated after it finishes. | spec RN-AI-13, RNF-INT-02 |
| `image_id` | uuid | N | FK. An image has 1..N analyses. | spec RN-AI-12 |
| `model_version_id` | uuid | N | FK to the exact version used | spec RNF-TRC-01 |
| `status` | text | N | `CHECK IN ('QUEUED','RUNNING','SUCCEEDED','FAILED')` | proposed (async pipeline) |
| `requested_by` | uuid | Y | Null = automatic on ingestion; filled on reprocessing | proposed, from RN-AI-17 |
| `requested_at`, `finished_at` | timestamptz | N / Y | | proposed |
| `predicted_label` | text | Y | Required when `SUCCEEDED` (CHECK) | spec §14 "result" |
| `confidence` | numeric(5,4) | Y | Score of `positive_label`. Required when `SUCCEEDED`. | spec §11.1 "AI confidence" |
| `scores` | jsonb | Y | All class scores | proposed |
| `is_possible_anomaly` | bool | Y | `confidence >= threshold` of the version. Required when `SUCCEEDED`. | spec RN-OCC-01 |
| `error_message` | text | Y | Only for `FAILED` | proposed |

### 3.13 `occurrence` and `occurrence_review`

| Column | Type | Null | Rule | Basis |
|---|---|---|---|---|
| `occurrence.id` | uuid | N | PK | spec |
| `project_id` | uuid | N | FK, used for filters and for the completion check | proposed |
| `image_id` | uuid | N | FK. `UNIQUE (image_id)`. | spec §14 · one per image, decided P1 |
| `origin_analysis_id` | uuid | N | FK + UK. The analysis that created it. | spec RN-OCC-01 |
| `status` | text | N | `CHECK IN ('AWAITING_REVIEW','CONFIRMED','DISCARDED','REVIEWED_CONFIRMED','REVIEWED_DISCARDED')`. Only a review changes it; a new analysis never does. | spec RN-OCC-02/04/09 |
| `created_at` | timestamptz | N | | spec |
| `occurrence_review.id` | uuid | N | PK. Append-only. | spec RN-OCC-07 |
| `occurrence_id` | uuid | N | FK. `UNIQUE (occurrence_id, sequence)`. | spec |
| `sequence` | int | N | 1 = first review; 2 or more = correction | proposed |
| `decision` | text | N | `CHECK IN ('CONFIRMED','DISCARDED')` | spec RN-OCC-04 |
| `justification` | text | Y | `CHECK (sequence = 1 OR length(trim(justification)) > 0)` | spec RN-OCC-08 |
| `reviewed_by`, `reviewed_at` | uuid, timestamptz | N | | spec §10.2 |

`occurrence.status` is stored and updated in the same transaction as the new review. That keeps the "awaiting review" filter and the completion check (RN-PRJ-15) to a simple query. *(proposed)*

### 3.14 `report_emission`

| Column | Type | Null | Rule | Basis |
|---|---|---|---|---|
| `id` | uuid | N | PK | spec |
| `code` | text | N | UK, `CHECK (code ~ '^REL-[0-9]{4}-[0-9]{6}$')` | spec §11.2 · restarts each year, decided P3 |
| `project_id` | uuid | N | FK | spec RN-REP-07 |
| `scope` | text | N | `CHECK IN ('FULL','PERIOD')` | spec RN-REP-03 |
| `period_start`, `period_end` | date | Y | Both filled when `PERIOD`, both null when `FULL`; `start <= end` | spec RN-REP-03 |
| `issued_by`, `issued_at` | uuid, timestamptz | N | Inserted only after the PDF was generated | spec RN-REP-07/09 |

No PDF column: the file is never kept (RN-REP-08).

### 3.15 `audit_event`

| Column | Type | Null | Rule | Basis |
|---|---|---|---|---|
| `id` | uuid | N | PK | spec |
| `occurred_at` | timestamptz | N | | spec RN-AUD-02 |
| `actor_type` | text | N | `CHECK IN ('USER','DEVICE','SYSTEM')` | proposed (e.g. the daily cleanup is SYSTEM) |
| `actor_user_id`, `actor_device_id` | uuid | Y | Exactly the one that matches `actor_type` (CHECK) | proposed |
| `organization_id`, `project_id` | uuid | Y | Filled when the event belongs to them. A Responsável sees only `project_id` values of their own projects. | spec RN-AUD-04/05 |
| `action` | text | N | e.g. `project.status_changed` | spec |
| `entity_type`, `entity_id` | text, uuid | N | | spec RN-AUD-02 |
| `before`, `after` | jsonb | Y | | spec RN-AUD-02 |

Immutable: the application's database role gets only `INSERT` and `SELECT` on this table. *(proposed, applied with the DDL)*

---

## 4. Rules a CHECK or UNIQUE cannot hold

These rules involve other rows or the current state, so the backend enforces them inside the transaction that changes the data (RNF-SEC-02):

| Rule | Basis |
|---|---|
| Never remove or inactivate the last active Admin | RN-ORG-15 |
| Project in Active/Archived keeps at least one active Responsável | RN-PRJ-04/05 |
| Responsável adds only users with a current membership in the project's organization | RN-PRJ-08 |
| Allowed project status transitions; Completed/Cancelled are final | RN-PRJ-12/13 |
| Completing or cancelling requires no occurrence in `AWAITING_REVIEW`; then every active allocation is closed with `PROJECT_CLOSED` | RN-PRJ-15, RF-PRJ-09 |
| Archived/Completed/Cancelled projects reject new images, analyses and allocations | RN-PRJ-14/16 |
| Inactivating a device closes its allocation and revokes the credential | RN-DEV-15 |
| The automatic image references the allocation in force at `captured_at` | §5.2 |
| Reprocessing only when `storage_status <> 'DELETED'` | RN-AI-16 |

---

## 5. Review with situations

| Situation | Result in the model | Mechanism |
|---|---|---|
| Same photo uploaded twice to the same project | Second one ignored and reported | `UNIQUE (project_id, sha256)` |
| Same photo in two projects | Accepted in both | Uniqueness is per project |
| Device retries a request that already arrived | No new image, no new analysis | Same unique key; the API returns the existing image |
| Negative image after 7 days | Binary removed; row, hash and analysis remain | `storage_key` null + `DELETED` |
| Device allocated to two projects at the same time | Blocked | Partial unique on the active allocation |
| Allocating a device from org A to a project of org B | Blocked by the database | Composite FKs with `organization_id` |
| Automatic image pointing to another device's allocation | Blocked | `FK (allocation_id, device_id, project_id)` |
| Two active model versions | Blocked | Partial unique on `is_active` |
| Correcting a review with no justification | Blocked | CHECK on `sequence` + `justification` |
| New model says "no anomaly" for an occurrence awaiting review | Occurrence stays awaiting review; both analyses visible | New `analysis` row; `occurrence.status` untouched |
| User changes from Visualizador to Responsável | Old row closed, new row open; history kept | Partial unique allows one current row |
| Completing a project with a pending occurrence | Blocked | Backend rule (section 4) |

No situation tested here contradicts the spec.

---

## 6. Decisions taken

The spec does not decide these. The team chose P1–P12 on 2026-11-24 P13–P29 on 2026-11-28 and P30–P32 on 2026-11-29. P18–P24 come from the team's prototype (screens O-05, O-06, P-03 to P-05, G-08, X-09/X-10); P25 and the reduced copy in P24 were decided on top of it.

| # | Question | Decision |
|---|---|---|
| P1 | Can one image have more than one occurrence? If a later analysis is positive again, does it create another one? | **One occurrence per image.** Later analyses only add to its history. |
| P2 | Where does the "technical evidence/telemetry" come from (RN-DEV-13, RF-COL-06)? The spec cites it but defines no entity. | Add `device.last_seen_at` (updated by a device heartbeat) now; a telemetry table only if the helmet needs more. |
| P3 | Does `REL-AAAA-NNNNNN` restart each year, or is it one sequence across all years? | Restart each year (year of `issued_at` in UTC), one sequence for the whole system. |
| P4 | Can a collection window cross midnight (e.g. 22:00–06:00)? | No in the MVP (`window_start < window_end`). |
| P5 | Is every automatic image an audit event, or only user uploads and captures (RN-AUD-03 says "uploads")? | Only user actions. Automatic images are already traceable through `image`. |
| P6 | How long is a password recovery link valid? | 1 hour, single use. |
| P7 | The user's name is not in the spec, only the e-mail. | Required `name` field. |
| P8 | The spec says the backend validates cross-organization references. Should the database guarantee it too? | Yes, with the composite FKs in 3.7, 3.8 and 3.10. It is cheap and closes RNF-SEC-08 at the source. |
| P9 | Who can send images to a project? | Any current member of the project, Responsável or Visualizador. An Admin without a role in the project cannot. |
| P10 | Who can review occurrences? | The project's Responsável and any Admin. The Visualizador sees the queue but does not decide. |
| P11 | What happens to an image sent while no model version is active? | It is accepted and stays `RECEIVED`, with no analysis. `python -m app.cli analyze-pending` (or `register-model --analyze-pending`) queues it once a version is active. |
| P12 | Password recovery by e-mail (RF-AUTH-07)? | Postponed until there is an e-mail server. `password_reset_token` stays in the schema, with no endpoint yet. |
| P13 | Who manages a project's team (add, change role, remove)? | The project's Responsável and any Admin. |
| P14 | Who changes a project's status? | The project's Responsável and any Admin. |
| P15 | Which status changes are allowed? | Active ↔ Archived; Active or Archived → Completed or Cancelled, which are final. |
| P16 | Can an inactive user be reactivated? | Yes, by an Admin. Reactivation always issues a new temporary password that must be changed at the next login. |
| P17 | Can someone leave an organization while still on one of its project teams? | No: they are removed from those teams first, so RN-PRJ-08 keeps holding after the fact. |
| P18 | Who can reprocess an image? | The project's Responsável and any Admin. |
| P19 | What does reprocessing do? | Adds a new `analysis` with the active version (`requested_by` filled). Earlier analyses stay, and human decisions are not changed. |
| P20 | Can an image without its binary be reprocessed? | No. A deleted negative is reprocessed only after the same file is sent again (RN-AI-16). |
| P21 | What happens when analyses of the same image disagree? | Both stay recorded. Divergence neither reopens the occurrence nor invalidates its review; a positive analysis on an image without an occurrence creates one (P1 still holds). |
| P22 | What does a Completed or Cancelled project block? | New images, analyses, reprocessing and reviews (including corrections). It stays readable. |
| P23 | Does activating a model version reprocess older images? | No. Only images never analyzed (`RECEIVED`) can be sent with `analyze-pending`. |
| P24 | Can the original file be downloaded? | No one downloads it, Admin included. The screen gets a reduced copy (JPEG, at most 1280 px, upright, without EXIF), generated on each request; the original never leaves the server. The worker reads the original from storage. |
| P25 | Can an image be reprocessed in an Archived project? | No. Archiving keeps reading and reviewing, but blocks reprocessing. |
| P26 | Who manages the device inventory (register, credential, operational status, inactivate)? | Only Admin. The inventory belongs to the organization, outside any project (D-01). |
| P27 | Who allocates, transfers and releases a device? | Admin and the Responsável of the target project; a transfer also needs the Responsável (or Admin) of the origin project, and releasing needs the current project's. |
| P28 | Does `device` keep model and firmware (shown in the prototype, D-02)? | Not for now; nothing in the system uses them yet. |
| P29 | Who publishes a new collection version? | The project's Responsável and any Admin, only while the project is Active. Every member can read the versions. |
| P30 | How does a phone on the local network open the camera to act as a device (`/dispositivo`)? | The development server runs on HTTPS with a self-signed certificate (`@vitejs/plugin-basic-ssl`); the phone accepts the certificate warning once. |
| P31 | Is an automatic capture outside the collection window accepted? | No. The API checks it against the collection version in force at `captured_at`, in the project's time zone; the window end is exclusive. |
| P32 | Which time is an automatic capture's `captured_at`? | The one the device sends, with time zone (RN-IMG-08). More than 5 minutes in the future, or before the allocation in force, is refused. The image references the allocation in force; a device without one is refused (D-12, keeping those captures, comes later). |

---

## 7. Validation limits

- Built from spec v1.1 only. No previous schema or code exists to compare against.
- Physical details (indexes, `ON UPDATE`, triggers, database roles) depend on the PostgreSQL version. They go in the DDL step.
- The Mermaid diagrams passed Moki's document check (syntax); the drawings were not inspected visually.
