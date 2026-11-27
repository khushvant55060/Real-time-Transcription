# Phase 1, Layer 3 — Test Strategy & Planning

## Purpose

Before coding, plan exactly what tests you'll write, in what order, and what they'll cover. This turns testing from an afterthought into a blueprint. When you know what tests you need, you naturally write more testable code.

---

## Step 1: Test Type Identification

Based on the task analysis (Layer 1) and impact analysis (Layer 2), Claude determines which types of tests are needed.

### 1.1 Test Types Decision Matrix

| Task Involves | Tests Needed |
|--------------|-------------|
| New function/class/utility | Unit tests |
| Changed function logic | Unit tests (update existing + add for new logic) |
| New API endpoint | Unit tests + integration tests + API contract tests |
| Changed API endpoint | Integration tests (verify existing behavior preserved) |
| Database changes | Migration tests + model tests |
| UI component (new) | Component tests + accessibility tests |
| UI component (changed) | Component tests + visual regression |
| User-facing flow | E2E tests for critical paths |
| External API integration | Unit tests with mocks + integration test with sandbox |
| Authentication/Authorization | Security-focused tests (access control, token handling) |
| File processing | Unit tests with sample files + edge case files |
| Background jobs/tasks | Unit tests + integration tests for queue behavior |
| Configuration changes | Smoke tests to verify app starts correctly |

### 1.2 Test Priority

Not all tests are equal. Write them in this order:

```
PRIORITY 1 (Write FIRST — before or alongside code):
  - Unit tests for core business logic
  - Tests for the happy path of new features
  - Tests for known edge cases from requirements

PRIORITY 2 (Write during implementation):
  - Integration tests for API endpoints
  - Error handling tests (what happens when things go wrong)
  - Authorization tests (who can/can't access what)

PRIORITY 3 (Write after core implementation):
  - Edge case tests discovered during coding
  - Performance-sensitive tests
  - Component/UI tests

PRIORITY 4 (Write before quality gate):
  - E2E tests for complete user flows
  - Cross-browser/responsive tests
  - Visual regression tests
```

---

## Step 2: Test Plan Template

Claude generates a concrete test plan based on the task.

### 2.1 Unit Test Plan

```
UNIT TESTS NEEDED:

File: tests/test_storage.py (NEW)
  For: src/services/storage.py

  test_upload_file_success
    - Input: valid JPEG file, 500KB
    - Expected: returns storage URL
    - Mocks: storage client (don't actually upload in tests)

  test_upload_file_too_large
    - Input: file exceeding 5MB limit
    - Expected: raises FileTooLargeError with size details
    - Mocks: none needed (validation happens before upload)

  test_upload_file_invalid_type
    - Input: .exe file
    - Expected: raises InvalidFileTypeError with allowed types list
    - Mocks: none needed

  test_upload_file_storage_failure
    - Input: valid file, storage service returns error
    - Expected: raises StorageError, logs error details
    - Mocks: storage client raises ConnectionError

  test_delete_file_success
    - Input: existing file URL
    - Expected: returns True, file removed from storage
    - Mocks: storage client

  test_delete_file_not_found
    - Input: non-existent file URL
    - Expected: returns False (idempotent, doesn't raise)
    - Mocks: storage client raises NotFoundError

---

File: tests/test_users.py (UPDATE)
  For: src/routes/users.py — new photo upload endpoint

  test_upload_photo_success
    - Input: authenticated user, valid photo file
    - Expected: 200, user object with profile_photo_url
    - Setup: create test user, mock storage

  test_upload_photo_unauthenticated
    - Input: no auth token, valid photo
    - Expected: 401

  test_upload_photo_other_user
    - Input: authenticated as user A, upload to user B
    - Expected: 403

  test_upload_photo_admin_for_user
    - Input: authenticated as admin, upload to any user
    - Expected: 200

  test_upload_photo_replaces_existing
    - Input: user already has photo, upload new one
    - Expected: 200, old photo deleted, new URL returned

  test_upload_photo_invalid_type
    - Input: authenticated user, .txt file
    - Expected: 400 with error message

  test_upload_photo_too_large
    - Input: authenticated user, 10MB file
    - Expected: 400 with size limit info

  test_upload_photo_user_not_found
    - Input: authenticated, upload to non-existent user ID
    - Expected: 404
```

### 2.2 Integration Test Plan

```
INTEGRATION TESTS NEEDED:

File: tests/integration/test_photo_upload_flow.py (NEW)

  test_full_upload_flow
    - Create user → upload photo → verify user has photo URL → 
      fetch user → photo URL in response → upload new photo → 
      old photo deleted → new URL in response
    
  test_upload_with_real_storage (marked @slow, optional)
    - Runs against real test storage bucket (not mocked)
    - Verifies the full pipeline works end-to-end
    - Only runs in CI or when explicitly requested
```

### 2.3 Edge Case Test Plan

```
EDGE CASE TESTS:

  test_upload_exactly_at_size_limit
    - File is exactly 5MB (boundary condition)
    - Expected: should succeed (limit is 5MB, not "less than 5MB")

  test_upload_zero_byte_file
    - Empty file
    - Expected: 400 error (file is empty)

  test_upload_corrupted_image
    - File has .jpg extension but isn't a valid image
    - Expected: 400 error (file validation beyond just extension)

  test_upload_concurrent_requests
    - Two upload requests at the same time for same user
    - Expected: both succeed, only latest photo URL is stored

  test_upload_unicode_filename
    - File named "фото_профиля.jpg" (non-ASCII)
    - Expected: succeeds, filename handled correctly

  test_upload_very_long_filename
    - File with 500-character name
    - Expected: filename truncated or hashed, upload succeeds

  test_upload_when_storage_quota_exceeded
    - Storage service returns QuotaExceededError
    - Expected: 503, appropriate error message
```

---

## Step 3: Test Data Strategy

### 3.1 Test Fixtures Planning

```
TEST FIXTURES NEEDED:

Existing fixtures to reuse:
  - test_user (from conftest.py) — regular authenticated user
  - test_admin (from conftest.py) — admin user
  - test_client (from conftest.py) — API test client

New fixtures to create:
  - sample_jpeg: 100x100 pixel JPEG, ~5KB (for success tests)
  - sample_png: 100x100 pixel PNG (for format variety)
  - large_file: 6MB file (for size limit tests)
  - invalid_file: .txt file renamed to .jpg (for type validation tests)
  - user_with_photo: test user that already has a profile photo (for replace tests)
```

### 3.2 Mock Strategy

```
MOCKING STRATEGY:

What to mock:
  ✅ Cloud storage client — don't upload real files in unit tests
  ✅ External API calls — don't hit real endpoints
  ✅ Email sending — don't send real emails
  ✅ Current time — when testing time-dependent logic

What NOT to mock:
  ❌ Your own business logic — test it for real
  ❌ Database (in integration tests) — use a test database
  ❌ Request validation — test actual validation logic
  ❌ Serialization — test actual response shapes

Mock library per stack:
  - Python: unittest.mock (built-in) or pytest-mock
  - JavaScript: jest.mock or sinon
  - .NET: Moq or NSubstitute
  - Go: gomock or testify/mock
```

---

## Step 4: TDD Approach (When to Apply)

### 4.1 When TDD Adds Value

| Scenario | TDD? | Reason |
|----------|------|--------|
| Pure business logic (calculations, transformations) | **YES** | Logic is clear, tests define the spec |
| Data validation rules | **YES** | Rules are known upfront, tests document them |
| Bug fix | **YES** | Write a test that reproduces the bug FIRST, then fix |
| New API endpoint | **PARTIAL** | Write contract test first, then implement |
| UI component | **NO** | Shape emerges during development, test after |
| Exploratory/prototype | **NO** | Requirements are still forming |
| Integration with external API | **NO** | Mock-first development, then integration test |

### 4.2 TDD Workflow

```
For each function/feature where TDD applies:

1. WRITE THE TEST FIRST (it will fail — this is correct)
   def test_calculate_tax_basic():
       assert calculate_tax(100, rate=0.1) == 10.0

2. WRITE MINIMUM CODE TO PASS
   def calculate_tax(amount, rate):
       return amount * rate

3. TEST PASSES → WRITE NEXT TEST (edge case)
   def test_calculate_tax_negative():
       with pytest.raises(ValueError):
           calculate_tax(-50)

4. CURRENT CODE FAILS → ADD THE LOGIC
   def calculate_tax(amount, rate):
       if amount < 0:
           raise ValueError("Amount cannot be negative")
       return amount * rate

5. REPEAT until all planned tests pass

6. REFACTOR — now that tests protect you, improve the code
   def calculate_tax(amount, rate=0.1):
       if amount < 0:
           raise ValueError("Amount cannot be negative")
       return round(amount * rate, 2)  # Added rounding
```

---

## Step 5: Coverage Targets

### 5.1 Coverage Goals for This Task

```
COVERAGE TARGETS:

New files (created in this task):
  - src/services/storage.py:   target 95%+
  - src/validators/upload.py:  target 95%+

Modified files:
  - src/routes/users.py:       target 85%+ (up from current {X}%)
  - src/models/user.py:        target 90%+ (maintain current level)
  - src/serializers/user.py:   target 85%+

Overall project:
  - Maintain above 70% minimum
  - Changed files must be above 80%
```

### 5.2 What NOT to Obsess Over

Coverage numbers are a guide, not a goal. Don't write meaningless tests to hit a number:
- Don't test getters/setters that are trivial
- Don't test framework behavior (Django's ORM, Express's routing)
- Don't test third-party library internals
- DO test your logic, your transformations, your business rules, your error handling

---

## How Claude Executes This Layer

1. **Review task analysis** — from `11-task-analysis.md` output
2. **Review impact analysis** — from `12-impact-analysis.md` output
3. **Determine test types needed** — based on what the task involves
4. **Generate test plan** — specific tests with inputs, outputs, mocks
5. **Plan test data** — fixtures, factories, sample files
6. **Define mock strategy** — what to mock, what to test for real
7. **Determine TDD applicability** — which parts benefit from test-first
8. **Set coverage targets** — per file, realistic and meaningful
9. **Present the test strategy** — structured, ready to follow during Phase 2

---

## Output: Test Strategy

```
═══════════════════════════════════════════════════════
  TEST STRATEGY
  Task: {task_title}
  Test Types: Unit, Integration, {others as needed}
  Total Tests Planned: {count}
  TDD Recommended: {YES for X, NO for Y}
═══════════════════════════════════════════════════════

  UNIT TESTS: {count} planned
  {Test plan per file}

  INTEGRATION TESTS: {count} planned
  {Test plan}

  EDGE CASE TESTS: {count} planned
  {Edge cases identified}

  TEST DATA:
  {Fixtures and mocks needed}

  COVERAGE TARGETS:
  {Per-file targets}

  Phase 1 complete → Ready to start coding (Phase 2)
═══════════════════════════════════════════════════════
```
