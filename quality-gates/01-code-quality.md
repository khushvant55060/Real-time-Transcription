# Layer 1 — Code Quality & Standards

## Purpose

Ensure all code follows consistent style, formatting, and quality standards. This is the first check because clean code makes all subsequent checks more reliable.

---

## What to Check

### 1.1 Linting (Find Code Problems)

Linting detects bugs, anti-patterns, and potential errors without running the code.

#### Python
```bash
# Check if ruff is available (preferred), fallback to flake8/pylint
# Ruff is fastest and covers most rules from flake8, pylint, isort, pyupgrade
ruff check . --output-format=json
# OR
flake8 . --format=json
# OR  
pylint **/*.py --output-format=json
```

**What to look for:**
- Unused imports and variables
- Undefined names and references
- Unreachable code after return/break/continue
- Bare `except:` clauses (should catch specific exceptions)
- Mutable default arguments (`def foo(bar=[])`)
- f-string without placeholders
- Comparison to None using `==` instead of `is`
- Use of `assert` in production code
- Wildcard imports (`from module import *`)
- Shadowing of built-in names (`list = [1,2,3]`)

#### JavaScript / TypeScript
```bash
# Check for eslint config
npx eslint . --format=json
# For TypeScript projects, also run:
npx tsc --noEmit --pretty
```

**What to look for:**
- `var` usage (should be `const`/`let`)
- Missing `await` on async calls
- Unused variables and imports
- `==` instead of `===`
- Console.log statements left in production code
- Missing error handling in async/await
- Prototype pollution patterns
- Implicit type coercion issues

#### .NET / C#
```bash
dotnet build --no-restore /warnaserror
# Or with Roslyn analyzers:
dotnet format analyzers --verify-no-changes --diagnostics
```

**What to look for:**
- Unused `using` statements
- Null reference potential (nullable reference types)
- Async methods missing `await`
- Disposable objects not properly disposed
- Empty catch blocks
- Magic numbers (should be constants)

#### Go
```bash
golangci-lint run --out-format=json
# Or basic:
go vet ./...
```

#### Rust
```bash
cargo clippy --all-targets --all-features -- -D warnings 2>&1
```

---

### 1.2 Formatting (Consistent Style)

Formatting ensures consistent visual style across the entire codebase.

#### Python
```bash
# Check only (don't modify yet — auto-fix comes in 07-auto-fix.md)
black --check --diff .
# Or with ruff:
ruff format --check --diff .
```

**Standards enforced:**
- Line length: 88 characters (Black default) or project-configured
- Consistent quotes (single or double, per project config)
- Trailing commas in multi-line structures
- Consistent indentation (4 spaces for Python)
- Blank lines between functions/classes per PEP 8

#### JavaScript / TypeScript
```bash
npx prettier --check "**/*.{js,jsx,ts,tsx,json,css,md}"
```

#### .NET / C#
```bash
dotnet format --verify-no-changes --report
```

---

### 1.3 Type Checking (Catch Type Errors)

Type checking finds mismatches between expected and actual types before runtime.

#### Python
```bash
# mypy (most common)
mypy . --ignore-missing-imports --show-error-codes
# Or pyright (faster, stricter)
pyright .
```

**What to look for:**
- Function called with wrong argument types
- Return type doesn't match declaration
- Attribute access on wrong type
- Missing type annotations on public functions (if project requires them)
- Incompatible types in assignments

#### TypeScript
```bash
npx tsc --noEmit --strict
```

#### .NET
Type checking is built into the C# compiler — covered by `dotnet build`.

---

### 1.4 Import Sorting & Organization

#### Python
```bash
# Check import order
isort --check-only --diff .
# Or with ruff:
ruff check --select I --diff .
```

**Expected order (PEP 8 / isort default):**
1. Standard library imports
2. Third-party imports
3. Local application imports
4. Separated by blank lines

#### JavaScript / TypeScript
```bash
# ESLint with import plugin handles this
npx eslint --rule 'import/order: error' .
```

---

### 1.5 Dead Code Detection

#### Python
```bash
# Vulture finds unused code
vulture . --min-confidence 80
```

#### JavaScript / TypeScript
```bash
# ts-prune finds unused exports
npx ts-prune
```

---

## How Claude Should Execute This Layer

1. **Detect stack** (already done in 00-master.md step)
2. **Check for project-specific configs** — look for `.flake8`, `pyproject.toml [tool.ruff]`, `.eslintrc.*`, `.prettierrc`, `editorconfig` etc. Use project configs when they exist.
3. **Run linting** — capture all warnings and errors
4. **Run formatting check** — capture all diffs (do NOT apply fixes yet)
5. **Run type checking** — capture all type errors
6. **Run import check** — capture all ordering issues
7. **Run dead code detection** — capture all unused code
8. **Classify each issue:**
   - **AUTO-FIXABLE**: formatting, import order, simple lint errors (unused imports, trailing whitespace)
   - **MANUAL-FIX**: logic errors, type mismatches, complex lint errors
   - **WARNING-ONLY**: dead code detection (may have false positives)
9. **Record all findings** for the report (file, line, issue, severity, fixable?)
10. **Proceed to Layer 2** regardless of findings (fixes happen in Layer 7)

---

## Severity Classification

| Severity | Examples | Blocks Push? |
|----------|----------|-------------|
| ERROR | Syntax errors, undefined variables, type errors | YES |
| WARNING | Unused imports, style violations, missing type hints | Only if project config treats as error |
| INFO | Dead code, complex expressions, long functions | NO |

---

## If Tools Are Not Installed

If the required linting/formatting tools are not installed in the project:

1. **Check if they're in project dependencies** (requirements.txt, package.json, etc.)
2. **If yes**: install them (`pip install`, `npm install`) and run
3. **If no**: run what Claude can check manually:
   - Read each changed file
   - Check for obvious issues (syntax errors, unused imports, formatting inconsistencies)
   - Note in the report that automated tools were not available
4. **Recommend** adding the tools to the project's dev dependencies
