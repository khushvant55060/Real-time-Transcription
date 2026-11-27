# Phase 1, Layer 2 — Impact Analysis, Architecture & Planning

## Purpose

Before writing code, understand the **blast radius** of your changes, make **architecture decisions** upfront, and plan any **database or API changes**. Changes designed in advance are cheaper than changes discovered during code review.

---

## Step 1: Codebase Impact Mapping

Claude scans the project and builds a map of everything the task will touch.

### 1.1 Direct Impact (Files You'll Change)

```
DIRECT IMPACT MAP:

Files to Modify:
  ├── src/models/user.py          (add profile_photo_url field)
  ├── src/routes/users.py         (add upload endpoint)
  ├── src/services/storage.py     (new file — upload utility)
  ├── tests/test_users.py         (add upload tests)
  └── alembic/versions/xxx.py     (migration — auto-generated)

Files to Create:
  ├── src/services/storage.py     (file storage utility)
  ├── src/validators/upload.py    (file validation logic)
  └── tests/test_storage.py       (storage utility tests)
```

### 1.2 Indirect Impact (Files Affected by Your Changes)

Claude traces imports, function calls, and data flow to find secondary effects:

```
INDIRECT IMPACT MAP:

src/models/user.py is imported by:
  ├── src/routes/users.py         ← you're already modifying this
  ├── src/routes/admin.py         ← admin user views — may need photo display
  ├── src/services/auth.py        ← auth uses User model — no impact (doesn't touch photo)
  ├── src/serializers/user.py     ← user serializer — NEEDS UPDATE to include photo URL
  └── src/tasks/email.py          ← email templates — may want to include photo

API endpoint /api/users/{id} is consumed by:
  ├── frontend/src/components/UserProfile.jsx    ← will expect photo_url in response
  ├── frontend/src/components/UserList.jsx       ← displays user avatars
  └── mobile-app (external)                      ← BREAKING CHANGE if field structure changes
```

### 1.3 Impact Classification

| Impact Level | Meaning | Action Required |
|-------------|---------|-----------------|
| **NONE** | File uses the module but is unaffected by your changes | No action |
| **MINOR** | Needs small update (add field to serializer, update type) | Note it, include in implementation |
| **MAJOR** | Needs significant changes to work with your updates | Plan the changes, estimate time |
| **BREAKING** | External consumers will break without updates | Versioning strategy needed, communication required |

---

## Step 2: Architecture & Design Decisions

For any task rated MEDIUM complexity or higher, Claude helps make design decisions upfront.

### 2.1 Architecture Decision Record (ADR) Template

For each significant decision:

```
DECISION: Where should uploaded files be stored?

CONTEXT:
  - The app currently has no file storage
  - Running on a single server with 50GB disk
  - Expected to scale to multiple servers in 6 months
  - Photos are typically 1-5MB each
  - ~1000 users, expected growth to 10K in a year

OPTIONS:
  
  Option A: Local filesystem
    ✅ Simple, no external dependency
    ✅ Fast (no network latency)
    ❌ Won't work with multiple servers
    ❌ Lost if server fails
    ❌ Manual backup needed
    
  Option B: Cloud storage (S3/GCS/Azure Blob)
    ✅ Scales infinitely
    ✅ Built-in redundancy and backups
    ✅ Works with multiple servers
    ❌ Adds external dependency
    ❌ Requires credentials management
    ❌ Network latency for uploads
    
  Option C: Database (BLOB storage)
    ✅ Single source of truth
    ✅ Transactional with user data
    ❌ Database size grows rapidly
    ❌ Poor performance for large files
    ❌ Complicates database backups

DECISION: Option B (Cloud storage)
REASON: Scaling to multiple servers in 6 months makes local storage a dead end.
         Cloud storage is the industry standard for file uploads.
TRADE-OFF: Added complexity now saves a migration later.
```

### 2.2 Common Architecture Decisions to Address

**Data flow decisions:**
- Where does data enter the system? (API, queue, webhook, cron)
- Where is data stored? (database, cache, file storage, external service)
- How does data flow between components? (direct call, event, queue, pub/sub)

**Pattern decisions:**
- Repository pattern or direct ORM calls?
- Service layer or logic in route handlers?
- Synchronous or asynchronous processing?
- Monolith endpoint or separate microservice?

**Scaling decisions:**
- Will this need caching? (Redis, in-memory, CDN)
- Will this need background processing? (Celery, Bull, Hangfire)
- Will this need rate limiting?
- What's the expected data volume in 6-12 months?

### 2.3 When to Flag for Team Discussion

Claude should recommend team discussion when:
- The decision affects more than the current feature (architectural precedent)
- The decision is irreversible or very expensive to change
- Multiple valid approaches exist with different long-term trade-offs
- The decision involves a new technology or pattern not yet used in the project

```
⚠️ RECOMMEND TEAM DISCUSSION:

This task requires introducing a message queue for the first time.
This sets an architectural precedent for how async work is handled
across the entire project.

Options: RabbitMQ vs Redis Queue vs AWS SQS
Each has different operational costs and patterns.

Recommend discussing with team before implementing.
```

---

## Step 3: Database Change Planning

If the task requires database changes, plan them completely before writing code.

### 3.1 Schema Change Analysis

```
DATABASE CHANGES:

Table: users
  ADD COLUMN: profile_photo_url VARCHAR(500) NULL
  - Nullable: YES (existing users won't have photos)
  - Default: NULL
  - Index: NO (not queried by this field)
  - Migration type: SAFE (add nullable column — no table lock on most DBs)

Table: upload_history (NEW)
  - id: UUID PRIMARY KEY
  - user_id: FK → users.id (ON DELETE CASCADE)
  - file_name: VARCHAR(255) NOT NULL
  - file_size: INTEGER NOT NULL
  - mime_type: VARCHAR(100) NOT NULL
  - storage_url: VARCHAR(500) NOT NULL
  - uploaded_at: TIMESTAMP DEFAULT NOW()
  - INDEX: (user_id, uploaded_at)
```

### 3.2 Migration Safety Rules

| Operation | Risk Level | Safe Approach |
|-----------|-----------|---------------|
| Add nullable column | **SAFE** | Standard migration, no data loss |
| Add NOT NULL column | **MODERATE** | Add as nullable first, backfill, then set NOT NULL |
| Rename column | **DANGEROUS** | Create new column, copy data, update code, drop old column (3-step deploy) |
| Drop column | **DANGEROUS** | Ensure no code references it first. Remove code refs → deploy → drop column → deploy |
| Change column type | **DANGEROUS** | Create new column, migrate data, update code, drop old |
| Add index on large table | **MODERATE** | Use `CREATE INDEX CONCURRENTLY` (Postgres) or equivalent to avoid table lock |
| Drop table | **CRITICAL** | Ensure complete backup, verify no references anywhere |

### 3.3 Migration Checklist

```
PRE-MIGRATION CHECK:
□ Migration is reversible (has a down/rollback method)
□ No destructive operations without backup plan
□ Large table operations use non-locking approach
□ Default values are set for new NOT NULL columns
□ Foreign key constraints have appropriate ON DELETE behavior
□ Indexes added for new columns used in WHERE/JOIN/ORDER BY
□ Migration tested locally on a copy of production data size
```

---

## Step 4: API Contract Design

If the task involves new or changed API endpoints, design them before coding.

### 4.1 Endpoint Design Template

```
ENDPOINT: POST /api/v1/users/{user_id}/photo

Purpose: Upload a profile photo for a user

Authentication: Required (Bearer token)
Authorization: User can only upload their own photo, admins can upload for any user

Request:
  Method: POST
  Content-Type: multipart/form-data
  Body:
    - photo: File (required)
      - Allowed types: image/jpeg, image/png, image/webp
      - Max size: 5MB
      - Min dimensions: 100x100
      - Max dimensions: 4000x4000

Response (Success — 200):
  {
    "id": "uuid",
    "profile_photo_url": "https://storage.example.com/photos/uuid.jpg",
    "updated_at": "2024-01-15T10:30:00Z"
  }

Response (Validation Error — 400):
  {
    "error": "validation_error",
    "message": "File too large",
    "details": {
      "max_size_bytes": 5242880,
      "actual_size_bytes": 10485760
    }
  }

Response (Unauthorized — 401):
  {
    "error": "unauthorized",
    "message": "Authentication required"
  }

Response (Forbidden — 403):
  {
    "error": "forbidden",
    "message": "Cannot upload photo for another user"
  }

Response (Not Found — 404):
  {
    "error": "not_found",
    "message": "User not found"
  }

Rate Limit: 10 requests per hour per user
```

### 4.2 API Design Principles

**RESTful conventions:**
- Use nouns for resources, not verbs (`/users` not `/getUsers`)
- Use HTTP methods correctly (GET=read, POST=create, PUT=replace, PATCH=update, DELETE=remove)
- Use proper status codes (200, 201, 204, 400, 401, 403, 404, 409, 422, 429, 500)
- Use consistent error response format across all endpoints
- Version the API (`/api/v1/`) if external consumers exist

**Backward compatibility:**
- Adding fields to responses is safe (additive change)
- Removing or renaming fields is a breaking change → version bump
- Adding optional request fields is safe
- Making an optional field required is a breaking change
- Changing field types is a breaking change

**Pagination (for list endpoints):**
```json
{
  "data": [...],
  "pagination": {
    "page": 1,
    "per_page": 20,
    "total": 150,
    "total_pages": 8
  }
}
```

**Filtering and sorting:**
```
GET /api/v1/users?role=admin&sort=-created_at&page=2&per_page=20
```

---

## Step 5: Third-Party Integration Planning

If the task involves external services or APIs:

### 5.1 Integration Checklist

```
THIRD-PARTY INTEGRATION: AWS S3

□ Credentials available (access key + secret key)
□ Credentials stored securely (env vars, not in code)
□ Sandbox/test environment available (test bucket)
□ Rate limits documented (3,500 PUT/s per partition)
□ Error handling planned:
  - Service unavailable → retry with exponential backoff
  - Rate limited → back off, queue for later
  - Invalid credentials → fail fast, alert
  - Network timeout → retry once, then fail
□ Fallback plan if service is down:
  - Queue uploads for retry
  - Show placeholder photo in the meantime
□ Monitoring:
  - Track upload success/failure rate
  - Track upload latency
  - Alert if failure rate exceeds 5%
□ Cost estimate:
  - Storage: ~$0.023/GB/month
  - PUT requests: $0.005 per 1,000
  - GET requests: $0.0004 per 1,000
  - Estimated monthly cost for 10K users: ~$5
```

---

## How Claude Executes This Layer

1. **Scan the codebase** — understand project structure, existing patterns, imports
2. **Build impact map** — trace all files affected by the planned changes
3. **Identify architecture decisions** — flag any that need to be made before coding
4. **Plan database changes** — schema changes, migration safety, rollback
5. **Design API contracts** — endpoints, request/response shapes, error handling
6. **Plan integrations** — credentials, rate limits, fallbacks, monitoring
7. **Present the analysis** — structured, with decisions highlighted
8. **Confirm with developer** — especially architecture decisions and breaking changes

---

## Output: Impact & Architecture Report

```
═══════════════════════════════════════════════════════
  IMPACT & ARCHITECTURE ANALYSIS
  Task: {task_title}
═══════════════════════════════════════════════════════

  IMPACT MAP:
  Direct changes:  {N} files
  Indirect impact: {N} files
  Breaking changes: {YES/NO — details}

  ARCHITECTURE DECISIONS:
  {Decisions with chosen options and reasoning}

  DATABASE CHANGES:
  {Schema changes with migration safety assessment}

  API CHANGES:
  {New/modified endpoints with contracts}

  THIRD-PARTY INTEGRATIONS:
  {Integration plans with fallbacks}

  Proceed to → Test Strategy (13-test-strategy.md)
═══════════════════════════════════════════════════════
```
