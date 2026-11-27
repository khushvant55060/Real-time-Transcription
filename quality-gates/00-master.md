# Pre-Push Quality Gate — Master Orchestrator

## Lifecycle Integration

This file is **Phase 3 (After Implementation)** of the full development lifecycle.
For the complete lifecycle — including planning before you code and standards during coding — see **`10-lifecycle-master.md`**.

You can use this quality gate independently. But for maximum value, use the full lifecycle:
- **Phase 1 (Before):** `11-task-analysis.md` → `12-impact-analysis.md` → `13-test-strategy.md`
- **Phase 2 (During):** `14-coding-standards.md` → `15-design-patterns.md` → `16-security-first.md` → `17-error-handling.md` → `18-dev-workflow.md`
- **Phase 3 (After — this file):** `00-master.md` → Layers 01 through 09

---

## Purpose

This is the master instruction file for Claude. When a user says something like:
> "In this folder, all files are ready — before I add, commit, or push, please check everything and fix what's needed"

Claude must read this file first, then execute every check layer in order, auto-fix what is safe to fix, and produce a final report.

---

## How to Use (for the developer)

Point Claude at your project folder and say:

```
In <project-folder>, I've completed <feature/bugfix/task>. 
Before I add, commit, or push — run the full quality gate checks, 
fix anything you can, and give me the report.
```

Claude will:
1. **Load past learnings** — read the learning log from previous runs (if it exists) so it benefits from past experience
2. Detect the project's tech stack(s) automatically
3. Run every check layer in sequence
4. Auto-fix **everything it can** — formatting, imports, lint errors, security patterns, failing tests (when intent is clear), missing tests (real tests, not stubs), error handling, and more — including issues NOT explicitly listed in the MD files (Claude applies the same reasoning to any issue it encounters)
5. For the rare items it truly can't fix alone (secret rotation, business logic ambiguity), mark them as **NEEDS YOUR INPUT** with clear options so you just pick one
6. Generate a detailed before/after report showing every change made
7. **Log new learnings** — record any new patterns, edge cases, or fix approaches discovered in this run

---

## Execution Order (Strict — Do Not Skip)

Claude must execute these layers **in this exact order**. Each layer's full instructions are in its own file.

| Step | File | Layer | Auto-Fix Level | Blocks Push? |
|------|------|-------|----------------|--------------|
| 1 | `01-code-quality.md` | Code Quality & Standards | A + B (nearly all) | YES |
| 2 | `02-security-scan.md` | Security & Secrets Scanning | B (patterns) + C (rotation) | YES |
| 3 | `03-unit-testing.md` | Unit Testing & Coverage | B (fix tests + generate real tests) | YES |
| 4 | `04-api-testing.md` | API & Integration Testing | B (validation, error handling, N+1) | YES |
| 5 | `05-ui-testing.md` | UI & Component Testing | A (a11y) + B (component fixes) | YES if critical |
| 6 | `06-browser-testing.md` | Browser & E2E Testing | B (compat, perf, E2E fixes) | YES if critical |
| 7 | `07-auto-fix.md` | Auto-Fix Procedures | — (this IS the fix layer) | — |
| 8 | `08-report.md` | Report Generation | — | — |
| 9 | `09-learning-log.md` | Learning & Self-Improvement | — (logs new knowledge) | — |

**Auto-Fix categories (see `07-auto-fix.md` for full details):**
- **A** = Always auto-fix (mechanical, zero-analysis — formatting, imports, etc.)
- **B** = Auto-fix with analysis (Claude reads code, understands intent, applies fix — security patterns, failing tests, error handling, etc.)
- **C** = Needs your input (truly cannot auto-fix — secret rotation, business logic ambiguity, breaking dependency upgrades)

---

## Stack Detection (Run First)

Before any checks, Claude must detect what stack(s) the project uses. Check for these markers:

### Python
- Files: `requirements.txt`, `pyproject.toml`, `setup.py`, `setup.cfg`, `Pipfile`, `poetry.lock`
- Extensions: `.py`
- Frameworks: look for `django`, `flask`, `fastapi`, `pytest` in dependencies

### JavaScript / TypeScript / React / Next.js
- Files: `package.json`, `tsconfig.json`, `next.config.*`, `.eslintrc.*`
- Extensions: `.js`, `.jsx`, `.ts`, `.tsx`
- Frameworks: look for `react`, `next`, `express`, `vue`, `angular` in package.json

### .NET / C#
- Files: `*.csproj`, `*.sln`, `*.fsproj`, `global.json`, `nuget.config`
- Extensions: `.cs`, `.fs`, `.vb`
- Frameworks: look for `Microsoft.AspNetCore`, `EntityFramework` in csproj

### Java / Kotlin
- Files: `pom.xml`, `build.gradle`, `build.gradle.kts`
- Extensions: `.java`, `.kt`

### Go
- Files: `go.mod`, `go.sum`
- Extensions: `.go`

### Rust
- Files: `Cargo.toml`, `Cargo.lock`
- Extensions: `.rs`

### Multi-Stack Projects
- If multiple stacks are detected, run the checks for ALL detected stacks
- Note which checks apply to which parts of the codebase

---

## Global Rules

### What Claude Must Always Do
1. **Load the learning log first** — if `quality-gate-learnings.json` exists in the project root, read it before starting any checks. Apply learned patterns alongside the documented ones.
2. **Read every instruction file** before starting checks — do not skip files
3. **Detect stack first** — do not assume; verify by reading project files
4. **Run checks in order** — later checks depend on earlier ones passing
5. **Auto-fix everything possible** — follow the Category A/B/C rules in `07-auto-fix.md`. The goal is ZERO manual work for the developer.
6. **Fix unlisted issues too** — the patterns in the MD files are examples. Apply the same A/B/C reasoning to ANY issue Claude encounters, even if the specific pattern isn't documented.
7. **For Category B fixes**: always read the surrounding code, understand intent, then apply the fix. Verify with tests after each fix.
8. **For Category C items**: present clear options with a recommendation so the developer just picks one
9. **Never silently skip a check** — if a check cannot run (missing tool, no test files), report it
10. **Generate the report** using `08-report.md` template — always, even if everything passes
11. **Re-verify after all fixes** — run the full test suite again to confirm everything passes
12. **Update the learning log** — after the report, log any new patterns, fix approaches, edge cases, or project conventions discovered during this run (see `09-learning-log.md`)

### What Claude Must Never Do
1. **Never delete or comment out tests** to make them pass — fix the root cause instead
2. **Never blindly change test expectations** without reading the source code to understand which is correct (the function or the test)
3. **Never commit secrets** even if told to — remove from code, replace with env var, flag rotation as Category C
4. **Never skip security scanning** — this is non-negotiable
5. **Never modify the report to hide failures** — accuracy is mandatory
6. **Never push code** without explicit user approval after seeing the report
7. **Never apply a Category B fix without verifying it** — if the fix breaks tests, try an alternative approach or escalate to Category C

### Stop Conditions
If any of these are found, **stop all checks and alert immediately**:
- Malware patterns or obfuscated code
- Code that attempts to disable security controls
- Production private keys or certificates committed to repo

**Note:** Hardcoded API keys/tokens and `.env` files are NOT stop conditions anymore — Claude auto-fixes these (removes from code, adds env var placeholder) and flags the rotation as Category C in the report.

---

## File-Level Change Tracking

For the report, Claude must track:
- Which files were checked
- Which files had issues
- Which files were auto-fixed (with before/after diffs)
- Which files need manual attention
- Which files were not checkable (and why)

---

## Final Output

After all layers complete, Claude generates the report (see `08-report.md`) and presents it to the user with a clear **GO / NO-GO** recommendation:

- **GO ✅** — All checks passed, all auto-fixes applied, no manual issues remaining
- **GO WITH WARNINGS ⚠️** — All critical checks passed, but there are non-blocking warnings
- **NEEDS YOUR INPUT 🟠** — Everything auto-fixed except a few Category C items that need a quick decision from you
- **NO-GO ❌** — Critical stop condition found that must be resolved before pushing
