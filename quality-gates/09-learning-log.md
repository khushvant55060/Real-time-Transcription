# Layer 9 — Learning Log (Self-Improvement System)

## Purpose

Make the quality gate system **smarter with every run**. After each quality gate execution, Claude logs any new patterns, fix approaches, edge cases, or failures it discovered. Before the NEXT run, Claude reads this log so it benefits from past experience.

This is how the system evolves from handling common cases to handling YOUR project's specific patterns and quirks.

---

## How It Works

### At the START of every quality gate run:
1. Claude checks if `quality-gate-learnings.json` exists in the project root
2. If it exists, Claude reads it and loads all learned patterns BEFORE starting Layer 1
3. These learned patterns supplement (not replace) the patterns in `01-code-quality.md` through `07-auto-fix.md`
4. Claude applies learned patterns alongside the documented ones

### At the END of every quality gate run (after Layer 8 report, before finishing):
1. Claude reviews what it encountered during this run
2. If it found anything new (see "What to Log" below), it appends to `quality-gate-learnings.json`
3. If the file doesn't exist, Claude creates it
4. Claude mentions in the report: "Added {N} new patterns to the learning log"

---

## What to Log

### Category 1: New Issue Patterns
Issues Claude found and fixed that aren't documented in the MD instruction files.

```json
{
  "type": "new_pattern",
  "discovered_date": "2024-01-15",
  "project": "my-api",
  "category": "B",
  "issue_type": "MongoDB NoSQL injection",
  "description": "User input passed directly to $where clause allows arbitrary JS execution",
  "example_before": "db.users.find({ $where: `this.name == '${userInput}'` })",
  "example_after": "db.users.find({ name: userInput })",
  "fix_approach": "Replace $where with standard query operators. If $where is truly needed, sanitize with mongo-sanitize library.",
  "layer_found_in": 2,
  "stack": "javascript",
  "framework": "express + mongoose"
}
```

### Category 2: New Fix Approaches
When Claude used a different or better approach than what's documented.

```json
{
  "type": "improved_fix",
  "discovered_date": "2024-01-15",
  "project": "my-api",
  "original_pattern": "SQL injection fix",
  "documented_approach": "Convert to parameterized query with %s placeholders",
  "new_approach": "Project uses SQLAlchemy ORM — rewrote raw SQL to ORM query instead of just parameterizing",
  "why_better": "ORM query is safer AND more maintainable. Parameterized raw SQL would work but doesn't match project conventions.",
  "example_before": "db.execute(f\"SELECT * FROM users WHERE email = '{email}'\")",
  "example_after": "User.query.filter_by(email=email).first()",
  "stack": "python",
  "framework": "flask + sqlalchemy"
}
```

### Category 3: Edge Cases & Gotchas
Unexpected situations where the standard fix didn't work or needed adjustment.

```json
{
  "type": "edge_case",
  "discovered_date": "2024-01-15",
  "project": "my-api",
  "pattern": "Bare except clause",
  "expected_fix": "Replace with specific exception types",
  "what_happened": "Function used bare except to catch SystemExit and KeyboardInterrupt intentionally — this was a CLI entry point that needed to catch everything for cleanup",
  "correct_action": "Keep bare except but add comment explaining why. Or use BaseException explicitly.",
  "lesson": "Before fixing bare except, check if the function is a top-level entry point or signal handler — these legitimately need broad exception catching.",
  "category_should_be": "B (not A — needs analysis)"
}
```

### Category 4: Project-Specific Conventions
Patterns unique to this project that Claude should follow in future runs.

```json
{
  "type": "project_convention",
  "discovered_date": "2024-01-15",
  "project": "my-api",
  "convention": "Error responses use custom ErrorResponse class",
  "details": "This project wraps all API errors in ErrorResponse(code, message, details) instead of plain jsonify({'error': ...}). Auto-generated error handling should use this pattern.",
  "example": "return ErrorResponse(404, 'User not found', {'user_id': user_id}).to_response()",
  "files_using_pattern": ["src/utils/errors.py", "src/routes/users.py", "src/routes/orders.py"],
  "applies_to": "All Category B error handling fixes"
}
```

### Category 5: Failed Fix Attempts
When Claude tried an auto-fix but it didn't work — so it doesn't repeat the same mistake.

```json
{
  "type": "failed_fix",
  "discovered_date": "2024-01-15",
  "project": "my-api",
  "issue": "Replacing pickle.loads with json.loads",
  "what_went_wrong": "The data being deserialized contained Python datetime objects which JSON can't handle natively",
  "correct_approach": "Use pickle.loads but with a restricted unpickler (RestrictedUnpickler class) that only allows safe types",
  "lesson": "Before replacing pickle with JSON, check if the serialized data contains Python-specific types (datetime, Decimal, set, etc.)",
  "reverted": true,
  "escalated_to": "Category C"
}
```

---

## Learning Log File Format

The learning log is stored as `quality-gate-learnings.json` in the project root.

```json
{
  "version": 1,
  "last_updated": "2024-01-15T10:30:00Z",
  "total_runs": 5,
  "total_learnings": 12,
  "learnings": [
    {
      "id": "L001",
      "type": "new_pattern",
      "discovered_date": "2024-01-15",
      "run_number": 5,
      "project": "my-api",
      "...": "rest of fields per category above"
    }
  ]
}
```

---

## How Claude Uses the Learning Log

### Before Starting Checks (Layer 0 — Learning Review):

```
1. Check: does `quality-gate-learnings.json` exist?
   - YES → read it, load all learnings into context
   - NO → proceed normally (first run)

2. For each learning entry:
   - "new_pattern" → add to the patterns Claude checks for in the relevant layer
   - "improved_fix" → prefer the improved approach over the documented one for matching scenarios
   - "edge_case" → add as a pre-check before applying the standard fix
   - "project_convention" → follow this convention when generating fixes
   - "failed_fix" → avoid this approach; use the correct_approach instead

3. Report at start: "Loaded {N} learned patterns from {R} previous runs"
```

### After Generating Report (Layer 9 — Learning Update):

```
1. Review all issues encountered in this run
2. For each issue, check: is this pattern in the MD files OR in the learning log?
   - YES → no action needed
   - NO → create a new learning entry

3. Review all fixes applied in this run
4. For each fix, check: did I use the documented approach, or something different?
   - Documented approach → no action needed
   - Different approach that worked better → log as "improved_fix"

5. Review any reverted fixes (auto-fix that failed verification)
   - Log each as "failed_fix" so it's not repeated

6. Check for project-specific conventions noticed during this run
   - Custom error handling patterns
   - Project-specific naming conventions
   - Framework customizations
   - Unique test patterns

7. Write updated learning log to `quality-gate-learnings.json`
8. Report: "Added {N} new learnings to the log"
```

---

## Learning Log Maintenance

### Growth Control
The learning log should not grow forever. Claude should:
- **Merge duplicate patterns** — if two entries describe the same thing, combine them
- **Mark outdated entries** — if a pattern was for an old framework version that's been upgraded, mark it as `"active": false`
- **Keep it project-scoped** — each project has its own `quality-gate-learnings.json`

### Maximum Size
If the learning log exceeds **100 entries**, Claude should:
1. Remove all `"active": false` entries
2. Merge similar patterns
3. Keep the most recent and most frequently useful patterns
4. Archive old entries to `quality-gate-learnings-archive.json`

### Sharing Across Projects
The learning log is per-project by default. However, entries of type `"new_pattern"` and `"edge_case"` that are NOT project-specific (they apply to any project using that stack) can be copied to a global learning file at `~/.claude/quality-gate-global-learnings.json` if the developer chooses.

---

## What Gets Smarter Over Time

| Run # | What Claude Knows |
|-------|-------------------|
| Run 1 | Only the patterns in the MD instruction files |
| Run 2 | MD files + patterns discovered in Run 1 |
| Run 5 | MD files + accumulated patterns from 4 prior runs |
| Run 10 | MD files + project conventions + edge cases + improved fix approaches from 9 runs |
| Run 20+ | Deep knowledge of THIS specific project's patterns, conventions, and gotchas |

**The result:** The more you use the quality gate, the better it gets at catching issues specific to YOUR codebase, YOUR frameworks, and YOUR team's conventions.

---

## Example: What a Learning Log Looks Like After 5 Runs

```json
{
  "version": 1,
  "last_updated": "2024-01-19T14:22:00Z",
  "total_runs": 5,
  "total_learnings": 8,
  "learnings": [
    {
      "id": "L001",
      "type": "project_convention",
      "discovered_date": "2024-01-15",
      "run_number": 1,
      "project": "my-api",
      "convention": "All API errors use ApiError exception class",
      "details": "Raise ApiError(status_code, message) instead of returning jsonify errors. Global handler converts to response.",
      "example": "raise ApiError(404, 'User not found')",
      "applies_to": "All error handling fixes"
    },
    {
      "id": "L002",
      "type": "new_pattern",
      "discovered_date": "2024-01-15",
      "run_number": 1,
      "project": "my-api",
      "category": "B",
      "issue_type": "Celery task missing retry logic",
      "description": "Celery tasks that call external APIs should have retry with exponential backoff",
      "fix_approach": "Add @app.task(bind=True, max_retries=3) and self.retry(exc=exc, countdown=2**self.request.retries)",
      "stack": "python",
      "framework": "celery"
    },
    {
      "id": "L003",
      "type": "edge_case",
      "discovered_date": "2024-01-16",
      "run_number": 2,
      "project": "my-api",
      "pattern": "f-string conversion from .format()",
      "expected_fix": "Category A — mechanical conversion",
      "what_happened": "Some .format() calls used lazy translation strings (gettext_lazy) which don't work in f-strings",
      "correct_action": "Skip f-string conversion for strings containing gettext_lazy or ugettext_lazy calls",
      "lesson": "Check for lazy translation strings before converting .format() to f-strings in Django projects"
    },
    {
      "id": "L004",
      "type": "improved_fix",
      "discovered_date": "2024-01-17",
      "run_number": 3,
      "project": "my-api",
      "original_pattern": "Missing null check",
      "documented_approach": "Add if x is None check",
      "new_approach": "Project uses pydantic — added Optional[Type] to the model field with a validator instead of inline null checks",
      "why_better": "Catches null at validation layer, not in business logic. More consistent with project patterns."
    },
    {
      "id": "L005",
      "type": "failed_fix",
      "discovered_date": "2024-01-17",
      "run_number": 3,
      "project": "my-api",
      "issue": "Converting os.system to subprocess.run",
      "what_went_wrong": "The command used shell pipes (cmd1 | cmd2) which don't work with subprocess.run list args",
      "correct_approach": "Use subprocess.run with shell=True but shlex.quote() each user input, OR split into two subprocess calls piped together",
      "lesson": "Check for shell features (pipes, redirects, wildcards) before converting os.system to subprocess list form",
      "reverted": true,
      "escalated_to": "Category B with adjusted approach"
    },
    {
      "id": "L006",
      "type": "new_pattern",
      "discovered_date": "2024-01-18",
      "run_number": 4,
      "project": "my-api",
      "category": "B",
      "issue_type": "Django signals without transaction.on_commit",
      "description": "post_save signals that trigger async tasks should use transaction.on_commit() to avoid race conditions where the task runs before the transaction is committed",
      "fix_approach": "Wrap task.delay() calls in transaction.on_commit(lambda: task.delay(...))",
      "stack": "python",
      "framework": "django + celery"
    },
    {
      "id": "L007",
      "type": "project_convention",
      "discovered_date": "2024-01-18",
      "run_number": 4,
      "project": "my-api",
      "convention": "Test fixtures use factory_boy, not raw model creation",
      "details": "All test data should use factories defined in tests/factories/. Never use Model.objects.create() directly in tests.",
      "example": "user = UserFactory(email='test@example.com') instead of User.objects.create(email='test@example.com')",
      "applies_to": "All test generation (Category B)"
    },
    {
      "id": "L008",
      "type": "new_pattern",
      "discovered_date": "2024-01-19",
      "run_number": 5,
      "project": "my-api",
      "category": "A",
      "issue_type": "print() statements left in production code",
      "description": "print() calls in non-CLI Python files should be replaced with logger calls",
      "fix_approach": "Replace print() with logger.info()/debug(). Add 'import logging; logger = logging.getLogger(__name__)' if not present. Skip files that are CLI scripts or management commands.",
      "stack": "python"
    }
  ]
}
```

Notice how by Run 5, Claude knows:
- This project's error handling pattern (L001)
- This project uses factory_boy for tests (L007)
- Django lazy strings break f-string conversion (L003)
- Shell pipes need special handling in subprocess conversion (L005)
- Project-specific async patterns with Celery + Django signals (L006)

**None of this was in the original MD files. The system learned it.**
