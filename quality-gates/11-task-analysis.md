# Phase 1, Layer 1 — Task Analysis & Scoping

## Purpose

Before writing a single line of code, fully understand WHAT you're building, WHY, and WHAT could go wrong. This prevents the most expensive kind of waste: building the wrong thing, or building the right thing in the wrong way.

---

## Step 1: Requirement Extraction

Claude reads the task description (ticket, message, verbal description) and extracts:

### 1.1 Core Requirements (Must Have)
```
For each requirement, extract:
- WHAT: What exactly needs to happen?
- WHERE: Which part of the system is affected?
- WHO: Who is the user/actor?
- WHEN: Any time constraints or triggers?
- INPUT: What data goes in?
- OUTPUT: What should come out?
- ACCEPTANCE: How do we know it's done correctly?
```

### 1.2 Implicit Requirements (Not Stated but Expected)
Things the task description doesn't say but industry standards require:
- **Input validation** — every user input must be validated
- **Error handling** — every operation that can fail must handle failure
- **Authentication/Authorization** — if the feature touches user data, who can access it?
- **Logging** — significant operations should be logged
- **Idempotency** — if it's an API endpoint, can it be safely retried?
- **Backward compatibility** — will this break existing clients/users?
- **Data integrity** — if it modifies data, what happens on partial failure?
- **Performance** — will this work at scale? What if there are 100K records instead of 10?

### 1.3 Ambiguity Detection
Claude identifies anything unclear or missing from the requirements:

```
⚠️ AMBIGUITY DETECTED:

1. "Users should be able to export their data"
   - Export to what format? CSV? JSON? PDF? All?
   - All data or just specific types?
   - Export the current state or historical data?
   → ASK BEFORE CODING

2. "Improve the search performance"
   - What is the current performance? (baseline)
   - What is the target? (under 200ms? under 500ms?)
   - For what data size?
   → ASK BEFORE CODING

3. "Add admin approval for new accounts"
   - What happens to accounts waiting for approval?
   - Can admins bulk approve?
   - Is there an auto-approve after X days?
   - What notification goes to the user?
   → ASK BEFORE CODING
```

**Rule:** Claude flags ambiguities and asks BEFORE the developer starts coding. Building on assumptions is how features get rebuilt.

---

## Step 2: Task Decomposition

Break the task into concrete, ordered implementation steps.

### 2.1 Decomposition Rules
- Each step should be **independently testable**
- Each step should take **no more than 1-2 hours**
- Steps should be ordered by **dependency** (what must exist before what)
- Each step should produce a **working state** (no half-broken intermediate states)

### 2.2 Decomposition Template

```
TASK: Add user profile photo upload feature

STEP 1: Database/Model Changes
  - Add `profile_photo_url` field to User model
  - Create migration
  - Testable: migration runs clean, field exists
  - Time: ~15 min

STEP 2: File Storage Setup
  - Configure cloud storage (S3/GCS/local)
  - Create upload utility function
  - Testable: can upload a file and get back a URL
  - Time: ~30 min

STEP 3: API Endpoint
  - POST /api/users/{id}/photo
  - Accept multipart/form-data
  - Validate file type (jpg, png, webp) and size (max 5MB)
  - Upload to storage, save URL to user model
  - Return updated user object
  - Testable: endpoint accepts upload, returns URL
  - Time: ~45 min

STEP 4: Authorization
  - Only the user themselves or admins can upload
  - Testable: other users get 403
  - Time: ~15 min

STEP 5: Frontend Integration (if applicable)
  - Upload component with preview
  - Progress indicator
  - Error handling (wrong type, too large)
  - Testable: can select file, see preview, upload
  - Time: ~45 min

STEP 6: Cleanup & Edge Cases
  - Delete old photo when new one is uploaded
  - Handle storage failures gracefully
  - Add rate limiting (max 10 uploads/hour)
  - Testable: old photo removed, failure handled
  - Time: ~30 min

TOTAL ESTIMATED TIME: ~3 hours
COMPLEXITY: MEDIUM
```

### 2.3 Complexity Assessment

| Complexity | Indicators | Action |
|-----------|------------|--------|
| **LOW** | Single file change, well-understood pattern, no new dependencies, existing test patterns | Proceed directly |
| **MEDIUM** | 3-5 files, some design decisions, may need new test fixtures | Plan design decisions before coding |
| **HIGH** | 6+ files, new patterns needed, database changes, external integrations | Full architecture review before coding |
| **VERY HIGH** | Cross-service changes, data migration, breaking changes, new infrastructure | Architecture review + team discussion recommended |

---

## Step 3: Risk Identification

### 3.1 Technical Risks

```
For each risk, assess:
- LIKELIHOOD: How likely is this to happen? (LOW/MEDIUM/HIGH)
- IMPACT: If it happens, how bad is it? (LOW/MEDIUM/HIGH/CRITICAL)
- MITIGATION: How do we prevent or handle it?
```

**Common technical risks to check:**

| Risk | Check For | Mitigation |
|------|-----------|------------|
| **Data loss** | Does this modify/delete existing data? | Soft delete, backups, reversible migrations |
| **Downtime** | Does this require deployment that breaks current users? | Blue-green deploy, feature flags, backward-compatible migrations |
| **Performance degradation** | Does this add queries, loops, or external calls to hot paths? | Profiling, caching, eager loading |
| **Security vulnerability** | Does this handle user input, authentication, or sensitive data? | Follow `16-security-first.md` strictly |
| **External dependency failure** | Does this rely on third-party APIs/services? | Circuit breakers, fallbacks, retries with backoff |
| **Race conditions** | Does this involve concurrent access to shared resources? | Locking, transactions, idempotency keys |
| **Breaking changes** | Does this change API contracts, database schemas, or shared interfaces? | Versioning, deprecation period, migration plan |

### 3.2 Dependency Risks

```
EXTERNAL DEPENDENCIES CHECK:
- Third-party APIs needed: {list}
  - Do we have API keys/credentials? YES/NO
  - Are there rate limits? YES — {limit}
  - Is there a sandbox/test environment? YES/NO
  - What happens if the API is down? {fallback plan}

- New libraries needed: {list}
  - License compatible? YES/NO
  - Actively maintained? YES/NO (last commit: {date})
  - Security advisories? YES/NO
  - Bundle size impact (frontend): +{size}

- Team dependencies: {list}
  - Waiting on another PR/task? YES — {which}
  - Needs code review from specific person? YES — {who}
  - Shared resource that might conflict? YES — {what}
```

### 3.3 Rollback Plan

For every task, Claude should identify:
```
IF THIS GOES WRONG, THE ROLLBACK PLAN IS:
1. Database changes: {reversible migration? manual fix needed?}
2. Code changes: {git revert sufficient? or manual cleanup?}
3. External state: {any external side effects that can't be undone?}
4. Data: {any user data affected that needs restoration?}

ROLLBACK COMPLEXITY: {SIMPLE (git revert) | MODERATE (revert + migration) | COMPLEX (manual intervention needed)}
```

---

## Step 4: Definition of Done

Before coding starts, establish what "done" means:

```
DEFINITION OF DONE FOR THIS TASK:

Functionality:
□ All acceptance criteria met
□ Edge cases handled ({list specific ones})
□ Error cases handled ({list specific ones})

Code Quality:
□ Follows project coding standards (14-coding-standards.md)
□ Follows design patterns appropriate for this feature (15-design-patterns.md)
□ No security vulnerabilities (16-security-first.md)
□ Proper error handling throughout (17-error-handling.md)

Testing:
□ Unit tests for all new functions/methods
□ Integration tests for new API endpoints
□ Edge case tests ({list specific ones})
□ Error case tests ({list specific ones})
□ Coverage meets threshold (80%+ for changed files)

Documentation:
□ Code comments for complex logic
□ API documentation updated (if endpoints changed)
□ README updated (if setup/config changed)
□ Migration notes (if database changed)

Deployment:
□ Migration runs clean
□ No breaking changes to existing API consumers
□ Feature flag in place (if gradual rollout needed)
□ Monitoring/alerts configured (if new service/endpoint)
```

---

## How Claude Executes This Layer

1. **Read the task description** — from the developer's message, ticket, or document
2. **Extract requirements** — core, implicit, and identify ambiguities
3. **Scan the codebase** — understand existing patterns, related code, test coverage
4. **Decompose into steps** — ordered, testable, time-estimated
5. **Assess complexity** — LOW/MEDIUM/HIGH/VERY HIGH
6. **Identify risks** — technical, dependencies, rollback plan
7. **Define "done"** — specific, checkable criteria
8. **Present the analysis** — structured, with questions for any ambiguities
9. **Wait for developer confirmation** before proceeding to Phase 2

**Critical:** If Claude finds ambiguities in Step 1, it asks the developer to clarify BEFORE proceeding. Building on assumptions creates rework.

---

## Output: Task Analysis Report

```
═══════════════════════════════════════════════════════
  TASK ANALYSIS
  Task: {task_title}
  Complexity: {LOW | MEDIUM | HIGH | VERY HIGH}
  Estimated Time: {hours}
  Risk Level: {LOW | MEDIUM | HIGH}
═══════════════════════════════════════════════════════

  REQUIREMENTS:
  {Extracted requirements with implicit ones added}

  ⚠️ QUESTIONS (must answer before coding):
  {Ambiguities found — numbered list}

  IMPLEMENTATION STEPS:
  {Ordered, testable steps with time estimates}

  RISKS:
  {Technical risks + mitigations}

  DEFINITION OF DONE:
  {Checklist}
  
  Proceed to → Impact Analysis (12-impact-analysis.md)
═══════════════════════════════════════════════════════
```
