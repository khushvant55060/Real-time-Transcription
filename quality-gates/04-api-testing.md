# Layer 4 — API & Integration Testing

## Purpose

Verify that API endpoints, service integrations, and database interactions work correctly. Ensure contracts are honored and responses match expected schemas.

---

## What to Check

### 4.1 Detect API Layer

First, determine what kind of API layer the project has.

**Framework detection:**

| Framework | Detection Files/Patterns |
|-----------|------------------------|
| FastAPI (Python) | `from fastapi import`, `app = FastAPI()` |
| Django REST (Python) | `rest_framework` in INSTALLED_APPS, `urls.py` with `api/` |
| Flask (Python) | `from flask import`, `@app.route` |
| Express (Node.js) | `express()` in app, `router.get/post/put/delete` |
| Next.js API Routes | `pages/api/` or `app/api/` directory |
| ASP.NET Core | `[ApiController]`, `Controllers/` directory |
| Spring Boot (Java) | `@RestController`, `@RequestMapping` |
| Gin/Echo/Fiber (Go) | `gin.Default()`, `echo.New()`, `fiber.New()` |

**API spec detection:**
- `openapi.yaml`, `openapi.json`, `swagger.yaml`, `swagger.json`
- `api-spec/` directory
- Inline decorators/annotations that generate specs

---

### 4.2 API Endpoint Validation

#### If API spec (OpenAPI/Swagger) exists:

```bash
# Validate spec itself is valid
# Python
pip install openapi-spec-validator
python -c "from openapi_spec_validator import validate; validate(open('openapi.yaml').read())"

# Node.js
npx @redocly/cli lint openapi.yaml
```

**Check that implementation matches spec:**
- Every endpoint in the spec has a corresponding route in code
- Every route in code is documented in the spec
- Request/response schemas match between spec and implementation
- HTTP methods match
- Required fields are enforced

#### If no API spec exists:

Claude should read the codebase and check:
1. **Route definitions** — find all endpoints
2. **Request validation** — are inputs validated before processing?
3. **Response consistency** — do similar endpoints return similar structures?
4. **Error handling** — do endpoints return proper error responses (not 500s for bad input)?
5. **HTTP method correctness** — GET doesn't modify data, POST/PUT for mutations

---

### 4.3 Run Existing API/Integration Tests

#### Python
```bash
# pytest with markers
pytest -m "integration" -v --tb=short
# Or tests in specific directories
pytest tests/integration/ -v --tb=short
pytest tests/api/ -v --tb=short
```

#### JavaScript / TypeScript
```bash
# Jest with tag
npx jest --testPathPattern="integration|api" --forceExit
# Or specific directory
npx jest tests/integration/ --forceExit
```

#### .NET
```bash
dotnet test --filter "Category=Integration" --no-build
```

**If integration tests require a running service:**
1. Check for `docker-compose.yml` or `docker-compose.test.yml`
2. Check for test database configuration
3. If infrastructure isn't available, **skip gracefully** and note in report
4. Never spin up production databases or external services

---

### 4.4 Request/Response Schema Validation

For each API endpoint detected, verify:

**Request validation:**
- Required fields are enforced (missing field → 400, not 500)
- Type validation works (string where int expected → 400)
- Boundary values handled (empty string, 0, negative numbers, very long strings)
- Null handling is correct

**Response validation:**
- Consistent envelope format (e.g., `{data: ..., error: null}` or `{results: [...], count: N}`)
- Proper HTTP status codes:
  - 200 for successful GET
  - 201 for successful POST (creation)
  - 204 for successful DELETE
  - 400 for bad request
  - 401 for unauthenticated
  - 403 for unauthorized
  - 404 for not found
  - 422 for validation error
  - 500 should never be returned for client errors
- Error responses include useful messages (not stack traces in production)
- Sensitive data not leaked in error messages

---

### 4.5 Database Interaction Checks

If the project uses a database:

**Migration checks:**
```bash
# Python/Django
python manage.py makemigrations --check --dry-run
# Python/Alembic (FastAPI, Flask)
alembic check
# .NET Entity Framework
dotnet ef migrations has-pending-model-changes
# Node.js/Prisma
npx prisma migrate status
# Node.js/Knex
npx knex migrate:status
```

**What to verify:**
- No pending migrations that haven't been created
- Migration files are included in the changeset (if models changed)
- No destructive migrations without data preservation strategy
- Indexes exist for frequently queried columns
- N+1 query patterns detected in ORM usage

**Common N+1 patterns to flag:**

```python
# Python/Django — BAD
for user in User.objects.all():
    print(user.profile.name)  # Hits DB for each user
# GOOD
for user in User.objects.select_related('profile'):
    print(user.profile.name)  # Single query

# Python/SQLAlchemy — BAD
users = session.query(User).all()
for user in users:
    print(user.orders)  # Lazy load hits DB each time
```

```javascript
// Node.js/Prisma — BAD
const users = await prisma.user.findMany();
for (const user of users) {
    const orders = await prisma.order.findMany({ where: { userId: user.id } });
}
// GOOD
const users = await prisma.user.findMany({ include: { orders: true } });
```

---

### 4.6 Third-Party Integration Checks

If the code calls external services (payment gateways, email, SMS, etc.):

1. **Verify mocking in tests** — external calls should be mocked, never hitting real services
2. **Check for timeout/retry logic** — external calls should have timeouts
3. **Check for error handling** — what happens when the external service is down?
4. **Verify no test credentials in code** — test/sandbox keys should be in env vars too

---

## How Claude Should Execute This Layer

1. **Detect API framework** and find all endpoints
2. **Check for API spec** (OpenAPI/Swagger) — validate if exists
3. **Run existing integration/API tests** if they exist
4. **Validate request/response patterns** in changed files
5. **Check database migrations** if applicable
6. **Scan for N+1 queries** in ORM usage
7. **Check third-party integration patterns** (mocking, timeouts, error handling)
8. **Classify findings:**
   - **ERROR**: Tests failing, missing migrations, SQL injection patterns
   - **WARNING**: Missing request validation, inconsistent responses, N+1 queries
   - **INFO**: Missing API spec, no integration tests for new endpoints
9. **Record all findings** for the report
10. **Proceed to Layer 5**

---

## Auto-Fix Capabilities

| Issue | Auto-Fixable? | How |
|-------|--------------|-----|
| Missing API test stubs | YES | Generate test stubs for new endpoints |
| Missing request validation | Partial | Can add basic type validation for common frameworks |
| Missing error handling in routes | NO | Requires understanding business logic |
| N+1 query patterns | NO | Report with suggested fix (eager loading) |
| Inconsistent response format | NO | Report with suggested standardization |
| Missing migrations | YES | Run migration generation command |

---

## If No API Layer Exists

If the project has no API layer (pure library, CLI tool, etc.):
1. **Skip endpoint and schema checks**
2. **Still check** database interactions if any
3. **Still check** external service integrations if any
4. **Note in report** that API checks were not applicable
5. **Proceed to Layer 5**
