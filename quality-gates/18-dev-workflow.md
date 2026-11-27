# Phase 2, Layer 5 — Developer Workflow: Git, Documentation, Performance & Testing Alongside

## Purpose

Professional development is more than writing code. This layer covers the **surrounding practices** that separate production-grade work from hobby projects: disciplined version control, documentation as you go, performance awareness, and testing alongside implementation. Claude enforces these **during coding** so nothing is left as a "cleanup task" that never happens.

---

## Standard 1: Git Hygiene

### 1.1 Commit Rules

```
RULES:
1. Commit EARLY and OFTEN — small, atomic commits
2. Each commit should be ONE logical change that compiles and passes tests
3. NEVER commit half-done work to a shared branch
4. NEVER commit secrets, credentials, or large binary files
5. ALWAYS write meaningful commit messages
```

### 1.2 Commit Message Format

```
Use Conventional Commits format:

<type>(<scope>): <short summary>

<optional body — explain WHY, not WHAT>

<optional footer — breaking changes, issue references>

TYPES:
  feat:     New feature
  fix:      Bug fix
  refactor: Code change that neither fixes a bug nor adds a feature
  docs:     Documentation changes
  test:     Adding or updating tests
  chore:    Build, CI, dependency updates
  perf:     Performance improvement
  style:    Formatting, semicolons, etc. (no code change)
  ci:       CI/CD configuration changes

RULES:
- Summary line: max 72 characters, imperative mood ("add" not "added")
- Body: wrap at 72 characters, explain WHY the change was made
- Reference issue/ticket numbers in the footer
```

```
EXAMPLES:

GOOD:
feat(auth): add JWT refresh token rotation

Refresh tokens are now rotated on each use to prevent token theft.
Old refresh tokens are invalidated immediately after rotation.

Closes #245

---

fix(orders): prevent duplicate charges on retry

When payment API times out and the client retries, the previous
charge was not checked before creating a new one. Added idempotency
key check using the order ID.

Fixes #312

---

BAD:
"fixed stuff"
"WIP"
"changes"
"update code"
"asdf"
"commit"
```

### 1.3 Branch Strategy

```
BRANCH NAMING:
  feature/   — new features          feature/user-authentication
  fix/       — bug fixes             fix/duplicate-charge-on-retry
  refactor/  — code improvements     refactor/extract-payment-service
  docs/      — documentation         docs/api-endpoint-reference
  test/      — test additions        test/order-service-edge-cases
  chore/     — maintenance           chore/upgrade-fastapi-0.100

RULES:
1. Branch from the latest main/develop
2. Keep branches SHORT-LIVED (1-3 days ideally, max 1 week)
3. Rebase on main before creating PR (resolve conflicts in YOUR branch)
4. Delete branch after merge
5. Never commit directly to main/develop
```

### 1.4 Pre-Commit Checklist

```
BEFORE EVERY COMMIT, verify:
□ Code compiles / runs without errors
□ All existing tests still pass
□ New tests added for new code
□ No secrets, credentials, or .env files staged
□ No debug statements (console.log, print, debugger) left in
□ No commented-out code
□ Linter and formatter have been run
□ Commit message follows convention
```

### 1.5 Gitea-Specific Practices

```
Since the team uses Gitea:

1. PULL REQUESTS:
   - Create PR with clear title and description
   - Link to issue/ticket in description
   - Add reviewers
   - Ensure CI passes before requesting review
   - Squash merge when feature has many small commits

2. ISSUES:
   - Reference issues in commit messages: "Fixes #123"
   - Use labels for categorization (bug, feature, enhancement)
   - Close issues via PR merge, not manually

3. PROTECTED BRANCHES:
   - main/master should require PR review
   - Enforce CI passing before merge
   - No force push to protected branches
```

---

## Standard 2: Documentation As You Code

### 2.1 What Must Be Documented

```
ALWAYS DOCUMENT:
✅ Public APIs (every endpoint: method, path, params, responses, errors)
✅ Public functions/methods (docstring with params, returns, raises)
✅ Complex business logic (WHY, not WHAT)
✅ Configuration options (what each env var does, valid values)
✅ Database schema changes (migration descriptions)
✅ Architecture decisions (ADRs for significant choices)
✅ Setup instructions (how to run the project locally)
✅ Deployment process (how to deploy to each environment)

DOCUMENT DURING CODING, NOT AFTER:
- Write the docstring BEFORE writing the function body
- Write the API doc BEFORE implementing the endpoint
- Write the migration description WHILE writing the migration
- Update README WHEN you change setup steps
```

### 2.2 README Template

```markdown
# Project Name

One-line description of what this project does.

## Quick Start

Prerequisites: [list required tools and versions]

\`\`\`bash
# Clone
git clone <repo-url>
cd project-name

# Install dependencies
[package manager install command]

# Set up environment
cp .env.example .env
# Edit .env with your values

# Run database migrations
[migration command]

# Start the application
[start command]
\`\`\`

The app is now running at http://localhost:PORT

## Development

### Running Tests
\`\`\`bash
[test command]
\`\`\`

### Code Style
[linting/formatting commands]

### Project Structure
[brief overview of folders]

## API Documentation
[link to API docs or brief overview]

## Deployment
[how to deploy, or link to deployment docs]

## Environment Variables

| Variable | Required | Description | Default |
|----------|----------|-------------|---------|
| DATABASE_URL | Yes | PostgreSQL connection string | — |
| JWT_SECRET | Yes | Secret for JWT signing | — |
| LOG_LEVEL | No | Logging level | INFO |
```

### 2.3 API Documentation

```python
# RULE: Every API endpoint gets inline documentation that generates
# an OpenAPI/Swagger spec automatically.

# FastAPI example — docs are built into the code
@router.post(
    "/orders",
    response_model=OrderResponse,
    status_code=201,
    summary="Create a new order",
    description="Creates a new order for the authenticated user. "
                "Validates stock availability and processes payment.",
    responses={
        400: {"description": "Invalid order data or insufficient stock"},
        401: {"description": "Authentication required"},
        402: {"description": "Payment declined"},
        409: {"description": "Duplicate order (idempotency key conflict)"},
    },
    tags=["Orders"],
)
async def create_order(
    request: CreateOrderRequest,
    current_user: User = Depends(get_current_user),
    idempotency_key: str = Header(description="Unique key to prevent duplicate orders"),
) -> OrderResponse:
    """
    Create a new order.

    - Validates all items are in stock
    - Processes payment via the configured payment provider
    - Sends confirmation email to the user
    - Returns the created order with status PENDING
    """
    ...
```

### 2.4 Changelog

```markdown
# RULE: Maintain a CHANGELOG.md for every project.
# Update it with every PR, not at release time.

# Changelog

## [Unreleased]

### Added
- JWT refresh token rotation for improved security (#245)
- Rate limiting on authentication endpoints (#250)

### Fixed
- Duplicate charges on payment retry (#312)
- Race condition in inventory reservation (#318)

### Changed
- Upgraded FastAPI from 0.95 to 0.100 (#320)
- Switched from bcrypt to argon2 for password hashing (#322)

## [1.2.0] - 2024-03-15

### Added
- Order export to CSV functionality
- Webhook notifications for order status changes
```

---

## Standard 3: Performance Awareness

### 3.1 Performance Rules During Coding

```
RULES — think about performance WHILE writing, not after:

1. DATABASE QUERIES:
   - NEVER query inside a loop (N+1 problem)
   - Use bulk operations (bulk insert, bulk update)
   - Add database indexes for columns used in WHERE, JOIN, ORDER BY
   - Use pagination for list endpoints (never return unbounded results)
   - Use SELECT only the columns you need (not SELECT *)

2. MEMORY:
   - Stream large files, don't load into memory
   - Use generators/iterators for large datasets
   - Close connections and file handles promptly
   - Be aware of memory leaks in long-running processes

3. NETWORK:
   - Batch API calls instead of calling one-by-one
   - Use connection pooling for databases and HTTP clients
   - Set timeouts on ALL external calls
   - Cache responses that don't change frequently

4. ALGORITHMS:
   - Know your Big-O for the data sizes you're working with
   - Use appropriate data structures (set for lookups, not list)
   - Avoid unnecessary copies of large data structures
```

### 3.2 N+1 Query Detection

```python
# BAD — N+1 query: 1 query for orders + N queries for users
def get_orders_with_users():
    orders = db.query("SELECT * FROM orders")  # 1 query
    for order in orders:
        order.user = db.query("SELECT * FROM users WHERE id = %s", order.user_id)  # N queries
    return orders

# GOOD — single query with JOIN
def get_orders_with_users():
    return db.query("""
        SELECT o.*, u.name as user_name, u.email as user_email
        FROM orders o
        JOIN users u ON o.user_id = u.id
    """)

# GOOD — ORM with eager loading
def get_orders_with_users():
    return session.query(Order).options(joinedload(Order.user)).all()

# GOOD — two queries (batch approach, avoids complex JOINs)
def get_orders_with_users():
    orders = session.query(Order).all()
    user_ids = [o.user_id for o in orders]
    users = session.query(User).filter(User.id.in_(user_ids)).all()
    user_map = {u.id: u for u in users}
    for order in orders:
        order.user = user_map[order.user_id]
    return orders
```

### 3.3 Pagination

```python
# RULE: EVERY list endpoint MUST support pagination.
# Never return unbounded results.

@router.get("/orders")
async def list_orders(
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
    sort_by: str = Query(default="created_at", description="Sort field"),
    sort_order: str = Query(default="desc", regex="^(asc|desc)$"),
) -> PaginatedResponse[OrderResponse]:
    offset = (page - 1) * page_size
    
    orders = await order_repo.find_all(
        offset=offset,
        limit=page_size,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    total = await order_repo.count()

    return PaginatedResponse(
        items=orders,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
    )
```

### 3.4 Caching Strategy

```python
# RULE: Cache data that is read often and changes rarely.
# Always set a TTL. Always have a cache invalidation strategy.

from functools import lru_cache
import redis

# Simple in-memory cache for small, static data
@lru_cache(maxsize=128)
def get_country_list() -> list[Country]:
    return db.query("SELECT * FROM countries ORDER BY name")

# Redis cache for shared/distributed caching
class CacheService:
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client

    async def get_or_set(self, key: str, factory, ttl_seconds: int = 300):
        """Get from cache, or compute and cache the result."""
        cached = await self.redis.get(key)
        if cached:
            return json.loads(cached)

        result = await factory()
        await self.redis.setex(key, ttl_seconds, json.dumps(result))
        return result

    async def invalidate(self, pattern: str):
        """Invalidate all keys matching a pattern."""
        keys = await self.redis.keys(pattern)
        if keys:
            await self.redis.delete(*keys)

# Usage
async def get_user_profile(user_id: str) -> UserProfile:
    return await cache.get_or_set(
        f"user:{user_id}:profile",
        lambda: user_repo.find_by_id(user_id),
        ttl_seconds=300,  # 5 minutes
    )

# Invalidate when user updates their profile
async def update_user_profile(user_id: str, data: ProfileUpdate):
    await user_repo.update(user_id, data)
    await cache.invalidate(f"user:{user_id}:*")
```

---

## Standard 4: Testing Alongside Implementation

### 4.1 Write Tests WITH Code, Not After

```
RULE: Every feature implementation includes its tests.
Tests are not a separate task — they are part of "done."

THE WORKFLOW:
1. Understand the requirement
2. Write the test (or at minimum, the test skeleton)
3. Write the implementation
4. Run the test — make it pass
5. Refactor if needed — tests ensure you don't break anything
6. Commit test AND implementation together

NEVER:
❌ "I'll add tests later" (you won't)
❌ Committing implementation without tests
❌ Writing all tests after all implementation
```

### 4.2 Test File Placement

```
RULE: Tests live alongside or mirror the source structure.

PATTERN A — Mirror structure (Python, Go, Java):
src/
  services/
    user_service.py
    order_service.py
tests/
  services/
    test_user_service.py
    test_order_service.py

PATTERN B — Co-located (React/TypeScript):
src/
  components/
    UserProfile/
      UserProfile.tsx
      UserProfile.test.tsx
      UserProfile.module.css
  services/
    user.service.ts
    user.service.test.ts

RULE: When you create a new source file, create its test file
at the same time — even if empty with a single placeholder test.
```

### 4.3 Minimum Test Coverage Per Feature

```
FOR EVERY NEW FEATURE, test:

1. HAPPY PATH — the normal, expected use case works
2. VALIDATION — invalid inputs are rejected with correct errors
3. EDGE CASES — empty inputs, boundary values, null/undefined
4. ERROR HANDLING — external failures are handled gracefully
5. AUTHORIZATION — unauthorized access is blocked

EXAMPLE — Adding a "create order" feature:

test_create_order_success()           # happy path
test_create_order_empty_items()       # edge case
test_create_order_negative_quantity() # validation
test_create_order_out_of_stock()      # business rule
test_create_order_payment_fails()     # external failure
test_create_order_unauthenticated()   # auth check
test_create_order_duplicate()         # idempotency
```

---

## Standard 5: Code Review Readiness

### 5.1 Self-Review Before PR

```
BEFORE creating a PR, Claude ensures:

□ All tests pass locally
□ No linter warnings
□ No TODO/FIXME without ticket numbers
□ No debug/print statements
□ No commented-out code
□ Commit history is clean (squash WIP commits)
□ PR description explains WHAT and WHY
□ Breaking changes are documented
□ Database migrations are reversible
□ Environment variable changes are documented
□ Dependencies are pinned to exact versions
```

### 5.2 PR Description Template

```markdown
## What

[Brief description of what this PR does]

## Why

[Why this change is needed — link to issue/ticket]

## How

[Brief description of the approach taken]

## Testing

[How this was tested — commands to run, scenarios covered]

## Checklist

- [ ] Tests added/updated
- [ ] Documentation updated
- [ ] No breaking changes (or documented in CHANGELOG)
- [ ] Database migration tested (up and down)
- [ ] Environment variables documented in .env.example
```

---

## How Claude Enforces This During Phase 2

While the developer is writing code, Claude:

1. **Checks commit hygiene** — flags oversized commits, missing messages, secrets in staged files
2. **Checks documentation** — flags public functions without docstrings, missing README sections
3. **Checks performance** — flags N+1 queries, unbounded queries, missing pagination
4. **Checks test coverage** — flags new code without corresponding test files
5. **Checks resource management** — flags unclosed connections, missing timeouts
6. **Checks caching** — suggests caching for repeatedly-fetched static data
7. **Generates PR descriptions** — auto-drafts from commit history when PR is created

**Key principle:** Professional development practices are habits built during coding, not cleanup tasks done after.
