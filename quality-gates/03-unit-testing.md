# Layer 3 — Unit Testing & Coverage

## Purpose

Verify that individual functions, methods, and classes work correctly in isolation. Ensure adequate test coverage exists, especially for new and changed code.

---

## What to Check

### 3.1 Discover and Run Unit Tests

#### Python
```bash
# pytest (most common)
pytest --tb=short --json-report --json-report-file=test-report.json -v
# Or with unittest
python -m pytest tests/ -v --tb=short
# Or if only unittest is used (no pytest):
python -m unittest discover -s tests -v
```

**Test file discovery:**
- Look for `tests/` or `test/` directory
- Look for files matching `test_*.py` or `*_test.py`
- Look for `conftest.py` (pytest configuration)
- Check `pyproject.toml` or `pytest.ini` or `setup.cfg` for test configuration

#### JavaScript / TypeScript
```bash
# Jest (most common for React)
npx jest --json --outputFile=test-report.json
# Or with coverage:
npx jest --coverage --json --outputFile=test-report.json
# Vitest
npx vitest run --reporter=json
# Mocha
npx mocha --reporter json > test-report.json
```

**Test file discovery:**
- Look for `__tests__/` directories
- Look for files matching `*.test.js`, `*.test.ts`, `*.spec.js`, `*.spec.ts`
- Check `jest.config.*` or `vitest.config.*` for configuration
- Check `package.json` for test scripts (`npm test`)

#### .NET / C#
```bash
dotnet test --logger "json;LogFileName=test-report.json" --no-build
# Or with more detail:
dotnet test --verbosity normal --logger "trx;LogFileName=test-report.trx"
```

**Test file discovery:**
- Look for projects ending in `.Tests.csproj` or `.Test.csproj`
- Look for files with `[Test]`, `[Fact]`, `[Theory]` attributes
- Check for NUnit, xUnit, or MSTest frameworks in csproj

#### Go
```bash
go test ./... -v -json > test-report.json
```

#### Rust
```bash
cargo test -- --format=json -Z unstable-options > test-report.json 2>&1
```

---

### 3.2 Code Coverage Analysis

#### Python
```bash
# pytest with coverage
pytest --cov=. --cov-report=json --cov-report=term-missing
# Or coverage.py directly
coverage run -m pytest
coverage json
coverage report --show-missing
```

#### JavaScript / TypeScript
```bash
# Jest
npx jest --coverage --coverageReporters=json-summary
# Istanbul/nyc
npx nyc --reporter=json-summary npm test
```

#### .NET
```bash
dotnet test --collect:"XPlat Code Coverage" /p:CollectCoverage=true /p:CoverageOutputFormat=json
```

#### Go
```bash
go test ./... -coverprofile=coverage.out -covermode=atomic
go tool cover -func=coverage.out
```

**Coverage thresholds (recommended defaults — project config overrides):**

| Metric | Minimum | Target |
|--------|---------|--------|
| Line coverage (overall) | 70% | 85%+ |
| Line coverage (new/changed code) | 80% | 95%+ |
| Branch coverage | 60% | 75%+ |
| Function coverage | 75% | 90%+ |

---

### 3.3 Changed-File Coverage Check

This is the most important coverage check: **new and modified code should have tests.**

#### How to identify changed files:
```bash
# Files changed compared to main/master branch
git diff --name-only main...HEAD
# Or unstaged changes
git diff --name-only
# Or staged changes
git diff --name-only --cached
```

#### What Claude should do:
1. Get the list of changed/new source files (exclude test files, configs, docs)
2. For each changed source file, check if a corresponding test file exists:
   - `src/utils/parser.py` → `tests/test_parser.py` or `tests/utils/test_parser.py`
   - `src/components/Button.tsx` → `src/components/Button.test.tsx` or `__tests__/Button.test.tsx`
   - `Services/UserService.cs` → `Tests/UserServiceTests.cs`
3. For files WITH tests: check that the tests cover the changed lines/functions
4. For files WITHOUT tests: flag as missing coverage

---

### 3.4 Test Quality Checks

Beyond just passing, verify test quality:

**Anti-patterns to flag:**
- Tests with no assertions (they always pass but test nothing)
- Tests that only check `is not None` without checking the actual value
- Tests that mock everything (testing mocks, not code)
- Duplicate test cases
- Tests that depend on execution order
- Tests with hardcoded sleep/delay (flaky)
- Tests that hit real external services (should be mocked)
- Overly broad try/except in tests that swallow real failures

**Patterns to look for:**
```python
# BAD — no assertion
def test_something():
    result = my_function()
    # forgot to assert

# BAD — useless assertion  
def test_something():
    result = my_function()
    assert result is not None  # What SHOULD it be?

# BAD — sleeping
def test_async_thing():
    start_process()
    time.sleep(5)  # Flaky — use polling or events
    assert check_result()

# BAD — external call
def test_payment():
    result = stripe.Charge.create(amount=100)  # Hits real Stripe!
```

---

### 3.5 Missing Test Detection for New Code

For every new function/method/class added in the changeset:

1. **Check if it has a corresponding test**
2. **If not, flag it** with severity based on:
   - Public function/method → HIGH (must have tests)
   - Private helper function → MEDIUM (should have tests if complex)
   - Configuration/constants → LOW (may not need tests)
   - `__init__`, `__str__`, simple getters → LOW (optional)

---

## How Claude Should Execute This Layer

1. **Find the test framework** — check project config and dependencies
2. **Run the full test suite** — capture pass/fail results
3. **Run coverage** — capture overall and per-file coverage
4. **Identify changed files** — compare against base branch
5. **Check changed-file coverage** — do new/modified files have tests?
6. **Check test quality** — scan test files for anti-patterns
7. **Detect missing tests** — find new functions without test coverage
8. **Classify findings:**
   - **ERROR**: Tests failing, coverage below minimum threshold
   - **WARNING**: New code missing tests, test anti-patterns found
   - **INFO**: Coverage improvement suggestions
9. **Record all findings** for the report
10. **Proceed to Layer 4**

---

## Auto-Fix Capabilities

| Issue | Auto-Fixable? | How |
|-------|--------------|-----|
| Missing test file | YES — generate stub | Create test file with skeleton test cases for each public function |
| Missing test for new function | YES — generate stub | Add test stub to existing test file |
| Failing tests | NO | Report the failure with full traceback |
| Low coverage | NO | Report which lines/branches are uncovered |
| Test anti-patterns | NO | Report with suggestion to fix |

**Test stub generation example (Python):**
```python
# Auto-generated test stub for src/utils/parser.py
import pytest
from src.utils.parser import parse_input, validate_schema

class TestParseInput:
    def test_parse_input_basic(self):
        """TODO: Test basic parsing functionality."""
        # Arrange
        # Act
        result = parse_input(...)
        # Assert
        assert result == expected

    def test_parse_input_empty(self):
        """TODO: Test with empty input."""
        pass

    def test_parse_input_invalid(self):
        """TODO: Test with invalid input."""
        pass

class TestValidateSchema:
    def test_validate_schema_valid(self):
        """TODO: Test with valid schema."""
        pass

    def test_validate_schema_invalid(self):
        """TODO: Test with invalid schema."""
        pass
```

---

## If No Tests Exist At All

If the project has zero tests:
1. **Do not block** — the project may be in early development
2. **Report it clearly** — "No test framework or test files detected"
3. **Recommend** setting up a test framework based on the detected stack
4. **Offer to generate** initial test stubs for all public functions in changed files
5. **Still proceed** to remaining layers
