# Layer 7 — Auto-Fix Procedures

## Purpose

After all checks have run (Layers 1–6), apply automatic fixes for as many issues as possible. Claude should fix everything it can safely reason about — not just trivial formatting, but also security patterns, failing tests (when the intent is clear), and code quality issues. The goal is **zero manual work** for the developer wherever possible.

---

## IMPORTANT: These Are Examples, Not an Exhaustive List

The patterns listed in this file are **common examples** to illustrate the fix approach for each category. They are NOT the only things Claude should fix.

**Claude must apply the same Category A/B/C reasoning to ANY issue it encounters**, even if the specific pattern is not listed below. The rule is:
- Can it be fixed mechanically with zero analysis? → **Category A** — fix it
- Can Claude read the code, understand the intent, and apply a correct fix? → **Category B** — fix it
- Is it truly ambiguous or requires access Claude doesn't have (external accounts, business decisions)? → **Category C** — present options

**Examples of unlisted issues Claude should still fix:**
- A new framework's equivalent of SQL injection (e.g., MongoDB injection via `$where`) → Category B
- A race condition in async code where the fix is clear from context → Category B
- An API endpoint missing rate limiting where the framework has a standard middleware → Category B
- A new type of insecure pattern Claude recognizes from its training → Category B
- A deprecated library function with a known modern replacement → Category A
- An environment-specific config that Claude can't determine (staging vs. production settings) → Category C

**The goal is always: fix everything you can, ask only when you truly must.**

---

## Three Categories of Auto-Fix

### CATEGORY A: ALWAYS AUTO-FIX (zero-analysis, guaranteed safe)
These are mechanical transformations that never change program behavior:
- Formatting and whitespace
- Import sorting and organization
- Removing unused imports
- Adding missing type annotations (where inferrable)
- Adding missing accessibility attributes (alt, aria-label, htmlFor, key, role, tabIndex)
- Adding missing `.gitignore` entries
- Adding `loading="lazy"` to below-fold images
- Adding `defer` to non-critical scripts
- Adding missing `key` props in React lists
- Converting `var` to `const`/`let` in JavaScript
- Replacing deprecated syntax with modern equivalents (e.g., `dict.has_key()` → `key in dict`)
- Fixing trailing whitespace, missing newlines at end of file
- Removing unused variables
- Fixing import paths after file renames
- Replacing `==` with `===` in JavaScript (and `!=` with `!==`)
- Converting `.format()` to f-strings in Python
- Adding missing `__init__.py` files in Python packages
- Fixing indentation inconsistencies

### CATEGORY B: AUTO-FIX WITH ANALYSIS (Claude reads code, understands intent, applies fix)
These require Claude to analyze the surrounding code to determine the correct fix. Claude reads the context, reasons about intent, and applies the fix automatically — no developer input needed.

**Security pattern fixes:**
```python
# SQL Injection — Claude rewrites to parameterized query
# Before
cursor.execute(f"SELECT * FROM users WHERE id = {user_id}")
# After (auto-fixed)
cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))

# Before (JavaScript)
db.query(`SELECT * FROM users WHERE id = ${userId}`)
# After (auto-fixed)
db.query('SELECT * FROM users WHERE id = $1', [userId])

# Before (.NET)
cmd.CommandText = $"SELECT * FROM Users WHERE Id = {userId}";
# After (auto-fixed)
cmd.CommandText = "SELECT * FROM Users WHERE Id = @id";
cmd.Parameters.AddWithValue("@id", userId);
```

```python
# Command Injection — Claude rewrites to safe subprocess
# Before
os.system(f"echo {user_input}")
# After (auto-fixed)
subprocess.run(["echo", user_input], check=True)
```

```python
# Insecure deserialization — Claude replaces with safe alternative
# Before
data = pickle.loads(untrusted_data)
# After (auto-fixed)
data = json.loads(untrusted_data)
# Note: Claude adds a comment explaining the security reason
```

```javascript
// XSS — innerHTML with user input
// Before
element.innerHTML = userInput;
// After (auto-fixed)
element.textContent = userInput;

// Before (React)
<div dangerouslySetInnerHTML={{ __html: userInput }} />
// After (auto-fixed)
<div dangerouslySetInnerHTML={{ __html: DOMPurify.sanitize(userInput) }} />
// Note: Claude adds DOMPurify import if not present
```

```python
# Weak cryptography — Claude upgrades to secure alternative
# Before
password_hash = hashlib.md5(password.encode()).hexdigest()
# After (auto-fixed)
import bcrypt
password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
# Note: Claude adds bcrypt to requirements.txt if not present
```

```javascript
// Insecure cookie
// Before
res.cookie('session', token);
// After (auto-fixed)
res.cookie('session', token, { httpOnly: true, secure: true, sameSite: 'strict' });
```

**Failing test fixes (when intent is clear from code):**

Claude reads BOTH the source code and the test, determines which is correct, and fixes the wrong one.

```python
# Scenario: Function was updated but test wasn't
# Source code (the NEW implementation — this is the truth):
def format_date(date):
    return date.strftime("%Y-%m-%d")  # Returns "2024-01-15"

# Failing test (outdated expectation):
def test_format_date():
    result = format_date(datetime(2024, 1, 15))
    assert result == "15-01-2024"  # OLD format — test is wrong

# Auto-fix: Claude sees the function returns "%Y-%m-%d" format,
# so the test expectation is outdated. Fix the test:
def test_format_date():
    result = format_date(datetime(2024, 1, 15))
    assert result == "2024-01-15"  # Matches actual function output
```

```python
# Scenario: New parameter added to function but test doesn't pass it
# Source code:
def create_user(name, email, role="viewer"):  # 'role' is new
    ...

# Failing test:
def test_create_user():
    user = create_user("John", "john@example.com")
    assert user.role == "admin"  # Wrong — default is "viewer" now

# Auto-fix: Claude reads default value and fixes test:
def test_create_user():
    user = create_user("John", "john@example.com")
    assert user.role == "viewer"  # Matches default parameter
```

```python
# Scenario: Import path changed
# Before (broken)
from app.utils.helpers import calculate_tax
# After (auto-fixed — Claude finds the actual file location)
from app.services.tax import calculate_tax
```

**Error handling fixes:**
```python
# Bare except — Claude adds specific exception
# Before
try:
    result = process_data(data)
except:
    return None
# After (auto-fixed — Claude reads what process_data can raise)
try:
    result = process_data(data)
except (ValueError, TypeError, KeyError) as e:
    logger.error(f"Failed to process data: {e}")
    return None
```

```python
# Missing error handling in API route
# Before
@app.route("/api/users/<int:user_id>")
def get_user(user_id):
    user = db.session.get(User, user_id)
    return jsonify(user.to_dict())  # Crashes if user is None

# After (auto-fixed)
@app.route("/api/users/<int:user_id>")
def get_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"error": "User not found"}), 404
    return jsonify(user.to_dict())
```

```javascript
// Missing async error handling
// Before
app.get('/api/data', async (req, res) => {
    const data = await fetchData();
    res.json(data);
});
// After (auto-fixed)
app.get('/api/data', async (req, res) => {
    try {
        const data = await fetchData();
        res.json(data);
    } catch (error) {
        console.error('Failed to fetch data:', error);
        res.status(500).json({ error: 'Internal server error' });
    }
});
```

**N+1 query fixes:**
```python
# Django N+1
# Before
users = User.objects.all()
for user in users:
    print(user.profile.name)  # N+1 queries
# After (auto-fixed)
users = User.objects.select_related('profile').all()
for user in users:
    print(user.profile.name)  # Single query
```

```javascript
// Prisma N+1
// Before
const users = await prisma.user.findMany();
for (const user of users) {
    const orders = await prisma.order.findMany({ where: { userId: user.id } });
}
// After (auto-fixed)
const users = await prisma.user.findMany({ include: { orders: true } });
```

**Missing request validation:**
```python
# FastAPI — Claude adds validation based on the function's usage
# Before
@app.post("/api/users")
async def create_user(request: Request):
    data = await request.json()
    name = data["name"]
    email = data["email"]

# After (auto-fixed — Claude creates a Pydantic model)
from pydantic import BaseModel, EmailStr

class CreateUserRequest(BaseModel):
    name: str
    email: EmailStr

@app.post("/api/users")
async def create_user(payload: CreateUserRequest):
    name = payload.name
    email = payload.email
```

**Missing null/undefined checks:**
```javascript
// Before
function getUserName(user) {
    return user.profile.name;
}
// After (auto-fixed)
function getUserName(user) {
    return user?.profile?.name ?? '';
}
```

```python
# Before
def get_user_name(user):
    return user.profile.name
# After (auto-fixed)
def get_user_name(user):
    if user is None or user.profile is None:
        return ""
    return user.profile.name
```

**Database migration generation:**
```bash
# If models changed but migration file is missing, generate it:
# Django
python manage.py makemigrations
# Alembic
alembic revision --autogenerate -m "auto-generated migration"
# Prisma
npx prisma migrate dev --name auto_migration
# Entity Framework
dotnet ef migrations add AutoMigration
```

**Test stub generation (complete, not just skeletons):**

When Claude generates test stubs, it should write REAL tests based on reading the function's code, not just empty placeholders:

```python
# For this function:
def calculate_tax(amount, rate=0.1):
    if amount < 0:
        raise ValueError("Amount cannot be negative")
    return round(amount * rate, 2)

# Claude generates REAL tests (not stubs):
import pytest
from app.utils.tax import calculate_tax

class TestCalculateTax:
    def test_basic_calculation(self):
        assert calculate_tax(100) == 10.0

    def test_custom_rate(self):
        assert calculate_tax(100, rate=0.2) == 20.0

    def test_zero_amount(self):
        assert calculate_tax(0) == 0.0

    def test_decimal_amount(self):
        assert calculate_tax(99.99) == 10.0

    def test_negative_amount_raises(self):
        with pytest.raises(ValueError, match="Amount cannot be negative"):
            calculate_tax(-50)

    def test_rounding(self):
        assert calculate_tax(33.33, rate=0.07) == 2.33
```

### CATEGORY C: NEEDS YOUR INPUT (truly cannot auto-fix — marked in report)
These are the ONLY items that require developer input. They are rare (5–10% of all issues):

- **Secret rotation** — Claude removes the hardcoded secret from code and adds a placeholder (`os.environ["API_KEY"]`), but YOU must go to the provider's dashboard and generate a new key. Claude cannot log into your AWS/Stripe/etc. accounts.
- **Business logic ambiguity** — when both the function AND the test could be correct, and Claude cannot determine intent from surrounding code, comments, or commit history. Example: a function returns a list sorted ascending, but the test expects descending — Claude can't know which is the intended behavior.
- **Breaking dependency upgrades** — upgrading from v2 to v3 of a library that changed its API. Claude flags the vulnerable version but won't blindly upgrade because the new API might require changes across many files.
- **Architectural decisions** — e.g., "this endpoint returns user data including email and phone number, but the new privacy policy says we should mask PII." Claude can't make policy decisions.
- **Data migration strategy** — destructive database migrations (dropping columns, changing types) where data preservation approach depends on business requirements.

**For every NEEDS YOUR INPUT item, Claude provides:**
1. The exact file and line
2. What the problem is
3. The 2–3 possible fixes (so you just pick one)
4. A recommendation (Claude's best guess)

Example in report:
```
🟠 NEEDS YOUR INPUT — 1 of 2
   File: src/services/order.py, Line: 67
   Problem: Function returns orders sorted by date ASC, 
            test expects DESC. Cannot determine intended sort order.
   
   Option A: Change function to sort DESC (matches test)
   Option B: Change test to expect ASC (matches function)
   Option C: Both are wrong — you specify the correct order
   
   Claude's recommendation: Option B (function was recently updated, 
   test looks outdated based on git blame showing test is 6 months old)
   
   → Tell Claude which option, and it will apply the fix automatically.
```

---

## Auto-Fix Execution Order

Apply fixes in this strict order to avoid conflicts:

### Step 1: Formatting Fixes (Category A)
```bash
# Python
black .
# Or
ruff format .

# JavaScript/TypeScript
npx prettier --write "**/*.{js,jsx,ts,tsx,json,css,md}"

# .NET
dotnet format

# Go
gofmt -w .

# Rust
cargo fmt
```

### Step 2: Import Fixes (Category A)
```bash
# Python
isort .
# Or
ruff check --select I --fix .

# JavaScript/TypeScript (via ESLint)
npx eslint --fix --rule 'import/order: error' .
```

### Step 3: Lint Fixes (Category A)
```bash
# Python — auto-fixable rules only
ruff check --fix .

# JavaScript/TypeScript
npx eslint --fix .

# Go
golangci-lint run --fix

# .NET
dotnet format analyzers
```

### Step 4: Security Pattern Fixes (Category B)
Claude reads each flagged security issue and applies the appropriate fix:
1. SQL injection → parameterized queries
2. Command injection → subprocess with list args
3. XSS → textContent or sanitization
4. Insecure deserialization → safe alternatives
5. Weak crypto → modern algorithms
6. Insecure cookies → add security flags
7. Missing CORS/CSRF protections → add middleware

### Step 5: Error Handling Fixes (Category B)
1. Bare except → specific exceptions
2. Missing null checks → add guards
3. Missing API error responses → add proper error handling
4. Missing async try/catch → wrap with error handling

### Step 6: Failing Test Fixes (Category B)
1. Read the source code to understand current behavior
2. Read the test to understand expected behavior
3. Determine which is "truth" (usually the source code, unless a test was clearly written for a spec)
4. Fix the wrong one
5. If unclear → move to Category C (NEEDS YOUR INPUT)

### Step 7: Query Optimization (Category B)
1. N+1 queries → eager loading
2. Missing indexes (suggest, don't apply — schema changes need migration)
3. Inefficient ORM patterns → optimized versions

### Step 8: Accessibility Fixes (Category A — UI projects only)
1. Missing `alt` on images
2. Missing `htmlFor` on labels
3. Click handlers on non-interactive elements → convert to buttons
4. Missing `key` props in lists
5. Missing ARIA attributes

### Step 9: Performance Fixes (Category A — UI projects only)
1. Add `loading="lazy"` to below-fold images
2. Add `defer` to non-critical scripts
3. Add `width`/`height` to images where determinable

### Step 10: .gitignore Fixes (Category A)
If `.gitignore` is missing entries for sensitive files:
```bash
# Add these if not already present:
.env
.env.*
!.env.example
*.pem
*.key
*.p12
*.pfx
credentials.json
service-account*.json
*.keystore
id_rsa
id_ed25519
node_modules/
__pycache__/
*.pyc
.pytest_cache/
.coverage
dist/
build/
*.log
.DS_Store
Thumbs.db
```

### Step 11: Test Generation (Category B)
For new functions/endpoints without tests, generate REAL tests (not stubs):
1. Read the function's code thoroughly
2. Understand input types, return types, edge cases, error conditions
3. Write complete, runnable tests with real assertions
4. Include happy path, edge cases, error cases, and boundary conditions

### Step 12: Database Migration Generation (Category B)
If models changed but migration is missing:
1. Run the framework's migration generation command
2. Review the generated migration for safety
3. If migration is destructive (drops data), move to Category C

### Step 13: Request Validation (Category B — API projects only)
1. Add Pydantic models (FastAPI/Python)
2. Add Joi/Zod schemas (Express/Node.js)
3. Add DataAnnotations (.NET)
4. Add validation middleware for unvalidated endpoints

---

## Tracking Every Fix

For EVERY auto-fix applied, Claude MUST record:

```json
{
  "file": "path/to/file.py",
  "line": 42,
  "category": "B",
  "issue": "SQL injection vulnerability",
  "fix_applied": "Converted to parameterized query",
  "before": "cursor.execute(f\"SELECT * FROM users WHERE id = {user_id}\")",
  "after": "cursor.execute(\"SELECT * FROM users WHERE id = %s\", (user_id,))",
  "analysis": "String interpolation in SQL query allows injection. Parameterized query is the standard safe alternative.",
  "safe": true,
  "behavior_change": false,
  "verified": true
}
```

This data feeds into the report (Layer 8).

---

## Fix Verification

After ALL auto-fixes are applied (all steps above):

1. **Re-run linting** — verify no new issues introduced
2. **Re-run formatting check** — verify everything is formatted
3. **Re-run type checking** — verify no new type errors
4. **Re-run ALL unit tests** — verify fixes didn't break anything
5. **Re-run integration tests** — verify Category B fixes work correctly
6. **If any re-run fails**: identify which fix caused it

```bash
# Full verification sequence (Python)
ruff check . && ruff format --check . && mypy . && pytest --tb=short -q

# Full verification sequence (JavaScript/TypeScript)
npx eslint . && npx prettier --check . && npx tsc --noEmit && npx jest --bail

# Full verification sequence (.NET)
dotnet format --verify-no-changes && dotnet build --warnaserror && dotnet test
```

**If verification fails after auto-fix:**
1. Identify which specific fix caused the failure
2. Attempt a second fix approach (Claude tries alternative solution)
3. If second attempt also fails: revert the fix and move to Category C (NEEDS YOUR INPUT)
4. Continue verifying remaining fixes
5. Mark reverted fixes in the report as "auto-fix attempted, reverted — needs your input"

---

## Summary of Auto-Fix Coverage

| Category | Issues Found By | Auto-Fix | Method |
|----------|----------------|----------|--------|
| Formatting | Layer 1 | A — Always | black/prettier/dotnet-format |
| Import order | Layer 1 | A — Always | isort/eslint-import |
| Unused imports | Layer 1 | A — Always | ruff --fix / eslint --fix |
| Simple lint errors | Layer 1 | A — Always | ruff --fix / eslint --fix |
| Type errors | Layer 1 | B — Analyze | Claude reads code and fixes type mismatches |
| Dead code | Layer 1 | B — Analyze | Claude verifies it's truly unused, then removes |
| Secrets in code | Layer 2 | B — Partial | Remove from code + add env var placeholder. Rotation = Category C |
| Vulnerabilities | Layer 2 | C — Input | Dependency upgrades may break things |
| SQL injection | Layer 2 | B — Analyze | Rewrite to parameterized queries |
| XSS patterns | Layer 2 | B — Analyze | Replace with safe alternatives |
| Command injection | Layer 2 | B — Analyze | Rewrite to subprocess with list args |
| Weak crypto | Layer 2 | B — Analyze | Upgrade to modern algorithms |
| Insecure cookies | Layer 2 | B — Analyze | Add security flags |
| .gitignore entries | Layer 2 | A — Always | Append missing entries |
| Failing tests | Layer 3 | B — Analyze | Read code + test, fix the wrong one |
| Missing tests | Layer 3 | B — Analyze | Generate REAL tests (not stubs) |
| Test anti-patterns | Layer 3 | B — Analyze | Rewrite with proper patterns |
| Missing error handling | Layer 4 | B — Analyze | Add appropriate error handling |
| Missing validation | Layer 4 | B — Analyze | Add validation models/schemas |
| N+1 queries | Layer 4 | B — Analyze | Add eager loading |
| Missing migrations | Layer 4 | B — Analyze | Generate migration file |
| Missing alt text | Layer 5 | A — Always | Add attribute |
| Missing form labels | Layer 5 | A — Always | Add label element |
| Missing key props | Layer 5 | A — Always | Add key attribute |
| Non-interactive clicks | Layer 5 | A — Always | Convert to button |
| Missing lazy loading | Layer 6 | A — Always | Add loading="lazy" |
| Blocking scripts | Layer 6 | A — Always | Add defer |
| Browser compat issues | Layer 6 | B — Analyze | Add polyfills or fallbacks |
| Failing E2E tests | Layer 6 | B — Analyze | Read flow, find root cause, fix |
| **Secret rotation** | Layer 2 | **C — Input** | **You must rotate at provider** |
| **Business logic ambiguity** | Layer 3 | **C — Input** | **You pick the correct option** |
| **Breaking dep upgrades** | Layer 2 | **C — Input** | **You decide upgrade strategy** |
| **Architectural decisions** | Any | **C — Input** | **You make policy/design call** |
| **Destructive migrations** | Layer 4 | **C — Input** | **You decide data strategy** |

---

## Learning Hook: Log New Discoveries

After completing all auto-fixes, **before generating the report**, Claude must check:

1. **Did I encounter any issue type NOT listed in this file?** If yes → log it to `09-learning-log.md`
2. **Did I use a fix approach that differs from what's documented here?** If yes → log the new approach
3. **Did I discover a new edge case or gotcha?** If yes → log it with context

This ensures the quality gate system gets smarter with every run. See `09-learning-log.md` for the logging format.
