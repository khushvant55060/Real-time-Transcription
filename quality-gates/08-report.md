# Layer 8 — Report Generation

## Purpose

After all checks (Layers 1–6) and auto-fixes (Layer 7) are complete, generate a comprehensive report that tells the developer exactly what happened, what was fixed, and — critically — the very few items (if any) that need their input. The goal is that most of the time the developer sees **GO** and just pushes.

---

## Report Structure

The report must follow this exact structure. Every section is mandatory — use "None" or "N/A" if a section has no items, never omit it.

---

### Section 1: Executive Summary

```
═══════════════════════════════════════════════════════
  QUALITY GATE REPORT
  Project: {project_name}
  Stack: {detected_stacks}
  Date: {timestamp}
  Branch: {current_branch}
  Files Checked: {count}
  Files Changed: {count}
═══════════════════════════════════════════════════════

  VERDICT: {GO ✅ | GO WITH WARNINGS ⚠️ | NEEDS YOUR INPUT 🟠 | NO-GO ❌}

  Summary:
  - Total Issues Found:    {count}
  - Auto-Fixed (Cat A):    {count} (mechanical fixes)
  - Auto-Fixed (Cat B):    {count} (analyzed & fixed by Claude)
  - Needs Your Input (C):  {count} ← THESE NEED YOU
  - Warnings:              {count}
  - Tests: {passed}/{total} passed ({pass_rate}%)
  - Coverage: {overall}% (changed files: {changed_coverage}%)
  - Risk Level: {LOW | MEDIUM | HIGH | CRITICAL}
═══════════════════════════════════════════════════════
```

**Verdict criteria:**
- **GO**: All issues found were auto-fixed (Category A + B). Zero Category C items. All tests pass after fixes. Coverage meets threshold. → Ready to push immediately.
- **GO WITH WARNINGS**: All issues auto-fixed. Zero Category C items. All tests pass. Some non-blocking warnings remain (coverage could be higher, optional improvements). → Can push, warnings are informational.
- **NEEDS YOUR INPUT**: Everything else was auto-fixed, but there are 1 or more Category C items that require a human decision. Each is listed with options so the developer just picks one. → Developer picks options, Claude applies them, then re-runs verification. If clean → GO.
- **NO-GO**: A stop condition was hit (see `00-master.md` stop conditions — e.g., production secrets that need immediate rotation, malware detected). → Cannot proceed until resolved.

---

### Section 2: 🟠 NEEDS YOUR INPUT (shown FIRST if any exist)

**This section appears immediately after the executive summary — before anything else — so the developer sees it right away.**

If there are ZERO Category C items, show:
```
═══════════════════════════════════════════════════════
  🟠 NEEDS YOUR INPUT: NONE
  Everything was auto-fixed. No decisions needed from you.
═══════════════════════════════════════════════════════
```

If there ARE Category C items, show each one with clear options:

```
═══════════════════════════════════════════════════════
  🟠 NEEDS YOUR INPUT: {count} item(s)
  
  Everything else was auto-fixed. These {count} items need 
  a quick decision from you. Pick an option for each, 
  and Claude will apply the fix.
═══════════════════════════════════════════════════════

  ┌─ INPUT #1 of {total} ─────────────────────────────
  │
  │  Type: Secret Rotation Required
  │  File: src/config/settings.py, Line: 14
  │  
  │  What happened: Claude found a hardcoded Stripe API key 
  │  and replaced it with os.environ["STRIPE_API_KEY"].
  │  The key "sk-live-4eC39..." has been REMOVED from code.
  │  
  │  What you need to do:
  │  → Go to Stripe Dashboard → API Keys → Roll Key
  │  → Set the new key as STRIPE_API_KEY in your .env
  │  
  │  Why Claude can't do this: Claude cannot log into 
  │  your Stripe account to rotate the key.
  │  
  │  ⏱️ Urgency: HIGH — the exposed key should be rotated 
  │  even though it's removed from code (it was in git history)
  │
  └────────────────────────────────────────────────────

  ┌─ INPUT #2 of {total} ─────────────────────────────
  │
  │  Type: Business Logic Ambiguity
  │  File: src/services/order.py, Line: 67
  │  
  │  Problem: Function sort_orders() returns orders sorted 
  │  by date ASCENDING, but the test expects DESCENDING. 
  │  Claude cannot determine the intended behavior.
  │  
  │  Pick one:
  │  
  │  [A] Fix the function → sort DESCENDING (match the test)
  │      Claude will change: sorted(orders, key=lambda o: o.date)
  │      To: sorted(orders, key=lambda o: o.date, reverse=True)
  │  
  │  [B] Fix the test → expect ASCENDING (match the function)  
  │      Claude will change: assert orders[0].date > orders[1].date
  │      To: assert orders[0].date < orders[1].date
  │  
  │  [C] Something else → tell Claude what the correct behavior is
  │  
  │  💡 Claude's recommendation: [B] — the function was updated 
  │  2 days ago, the test hasn't changed in 3 months. The function 
  │  is likely correct and the test is outdated.
  │
  └────────────────────────────────────────────────────

  ┌─ INPUT #3 of {total} ─────────────────────────────
  │
  │  Type: Breaking Dependency Upgrade
  │  File: requirements.txt, Line: 8
  │  
  │  Problem: Package `cryptography==3.4.8` has a CRITICAL 
  │  vulnerability (CVE-2023-XXXXX). Upgrading to 41.0+ 
  │  changes the API and would affect 3 files.
  │  
  │  Pick one:
  │  
  │  [A] Upgrade + fix all 3 files (Claude will do this)
  │      Files affected: src/auth/tokens.py, src/utils/crypto.py, 
  │      src/services/encryption.py
  │      Estimated changes: ~15 lines across 3 files
  │  
  │  [B] Pin to safe patch version (if one exists)
  │      Claude will check for a patched 3.x version
  │  
  │  [C] Skip for now (add to tech debt backlog)
  │      Claude will add a TODO comment and suppress the warning
  │  
  │  💡 Claude's recommendation: [A] — the API changes are 
  │  straightforward (method renames), and Claude can handle 
  │  all 3 files automatically.
  │
  └────────────────────────────────────────────────────
```

**After the developer picks options, Claude:**
1. Applies the chosen fix for each item
2. Re-runs the full verification suite
3. Updates the report
4. If clean → changes verdict to **GO**

---

### Section 3: Layer-by-Layer Results

For each layer (1–6), report:

```
───────────────────────────────────────────────────────
  LAYER {N}: {Layer Name}
  Status: {PASSED ✅ | WARNINGS ⚠️ | FAILED ❌ | SKIPPED ⏭️}
  Issues: {count} found, {count} auto-fixed (A), {count} auto-fixed (B), {count} needs input (C)
───────────────────────────────────────────────────────

  {If PASSED}: All checks passed. All issues auto-fixed.
  {If WARNINGS}: Checks passed. Non-blocking improvements available.
  {If FAILED}: Issues found — {count} auto-fixed, {count} need your input.
  {If SKIPPED}: {Reason — e.g., "No UI layer detected"}
```

---

### Section 4: Auto-Fix Report (Before → After)

**This section shows everything Claude fixed automatically — both Category A and Category B.**

```
═══════════════════════════════════════════════════════
  AUTO-FIX REPORT
  Category A (Mechanical):  {count} fixes
  Category B (Analyzed):    {count} fixes
  Total Fixes Applied:      {count}
  All fixes verified:       {YES/NO}
═══════════════════════════════════════════════════════

──── CATEGORY A FIXES (Mechanical) ────────────────────

  Fix #1: Removed unused import
  File: src/utils/parser.py, Line: 3
  ┌─ BEFORE ──────────────────────────────
  │ import os
  │ import json
  │ import sys  ← unused
  │ from datetime import datetime
  └───────────────────────────────────────
  ┌─ AFTER ───────────────────────────────
  │ import json
  │ from datetime import datetime
  └───────────────────────────────────────
  Behavior Change: NO
  Verification: ✅ Passed

  ─────────────────────────────────────────

  Fix #2: Formatted code with Black
  File: src/models/user.py
  ┌─ BEFORE ──────────────────────────────
  │ def get_name( self,first:str,last:str )->str:
  │     return first+" "+last
  └───────────────────────────────────────
  ┌─ AFTER ───────────────────────────────
  │ def get_name(self, first: str, last: str) -> str:
  │     return first + " " + last
  └───────────────────────────────────────
  Behavior Change: NO
  Verification: ✅ Passed

──── CATEGORY B FIXES (Analyzed by Claude) ────────────

  Fix #3: Fixed SQL injection vulnerability
  File: src/routes/users.py, Line: 34
  Analysis: String interpolation in SQL query allows injection.
            Parameterized query is the standard safe replacement.
  ┌─ BEFORE ──────────────────────────────
  │ cursor.execute(f"SELECT * FROM users WHERE email = '{email}'")
  └───────────────────────────────────────
  ┌─ AFTER ───────────────────────────────
  │ cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
  └───────────────────────────────────────
  Behavior Change: NO (same query result, now injection-safe)
  Verification: ✅ Passed (all tests still pass)

  ─────────────────────────────────────────

  Fix #4: Fixed failing unit test (outdated expectation)
  File: tests/test_parser.py, Line: 28
  Analysis: Function format_date() was updated to return ISO format 
            (YYYY-MM-DD). Test still expected old format (DD-MM-YYYY).
            Function is the source of truth (recently updated).
  ┌─ BEFORE ──────────────────────────────
  │ def test_format_date():
  │     result = format_date(datetime(2024, 1, 15))
  │     assert result == "15-01-2024"
  └───────────────────────────────────────
  ┌─ AFTER ───────────────────────────────
  │ def test_format_date():
  │     result = format_date(datetime(2024, 1, 15))
  │     assert result == "2024-01-15"
  └───────────────────────────────────────
  Behavior Change: NO (test now matches actual function output)
  Verification: ✅ Passed

  ─────────────────────────────────────────

  Fix #5: Added missing error handling
  File: src/routes/users.py, Line: 88
  Analysis: create_user endpoint raised IntegrityError on duplicate 
            email but had no handler — resulted in 500 instead of 409.
  ┌─ BEFORE ──────────────────────────────
  │ @app.route("/api/users", methods=["POST"])
  │ def create_user():
  │     user = User(name=data["name"], email=data["email"])
  │     db.session.add(user)
  │     db.session.commit()
  │     return jsonify(user.to_dict()), 201
  └───────────────────────────────────────
  ┌─ AFTER ───────────────────────────────
  │ @app.route("/api/users", methods=["POST"])
  │ def create_user():
  │     user = User(name=data["name"], email=data["email"])
  │     try:
  │         db.session.add(user)
  │         db.session.commit()
  │     except IntegrityError:
  │         db.session.rollback()
  │         return jsonify({"error": "User with this email already exists"}), 409
  │     return jsonify(user.to_dict()), 201
  └───────────────────────────────────────
  Behavior Change: YES (500 → 409 for duplicates — this is the correct behavior)
  Verification: ✅ Passed (test_create_user_duplicate now passes)

  ─────────────────────────────────────────

  Fix #6: Generated real unit tests for new function
  File: tests/test_helpers.py (NEW FILE)
  Analysis: calculate_tax() had 0% coverage. Claude read the function,
            understood its logic, and generated complete tests.
  ┌─ GENERATED ───────────────────────────
  │ import pytest
  │ from app.utils.helpers import calculate_tax
  │
  │ class TestCalculateTax:
  │     def test_basic_calculation(self):
  │         assert calculate_tax(100) == 10.0
  │
  │     def test_custom_rate(self):
  │         assert calculate_tax(100, rate=0.2) == 20.0
  │
  │     def test_zero_amount(self):
  │         assert calculate_tax(0) == 0.0
  │
  │     def test_negative_raises(self):
  │         with pytest.raises(ValueError):
  │             calculate_tax(-50)
  │
  │     def test_rounding(self):
  │         assert calculate_tax(33.33, rate=0.07) == 2.33
  └───────────────────────────────────────
  Verification: ✅ All 5 tests pass
```

---

### Section 5: Test Results Summary

**This shows test results AFTER all auto-fixes have been applied.**

```
═══════════════════════════════════════════════════════
  TEST RESULTS (after auto-fixes)
═══════════════════════════════════════════════════════

  Unit Tests:     49 passed, 0 failed, 0 skipped  (was: 47 passed, 2 failed)
  Integration:    12 passed, 0 failed, 1 skipped
  Component:      23 passed, 0 failed, 0 skipped
  E2E:            8 passed, 0 failed, 0 skipped
  ─────────────────────────────────────────
  Total:          92 passed, 0 failed, 1 skipped (100%)

  Tests Fixed by Auto-Fix:
  ✅ tests/test_parser.py::test_format_date — was FAILING, now PASSES
     Fix: Updated test expectation to match new ISO date format
  ✅ tests/test_api.py::test_create_user_duplicate — was FAILING, now PASSES
     Fix: Added IntegrityError handler returning 409 instead of 500

  Tests Generated by Auto-Fix:
  ✅ tests/test_helpers.py — NEW (5 tests for calculate_tax function)
     All 5 tests passing

  Remaining Skipped Tests:
  ⏭️ tests/integration/test_email.py::test_send_welcome — skipped (requires SMTP server)
```

---

### Section 6: Coverage Report

```
═══════════════════════════════════════════════════════
  CODE COVERAGE (after auto-fixes)
═══════════════════════════════════════════════════════

  Overall Coverage: 83.1% (threshold: 70%) ✅
  Coverage Before Fixes: 78.3% → After: 83.1% (+4.8%)

  Changed Files Coverage:
  ┌──────────────────────────────┬────────┬───────────┬──────────┐
  │ File                         │ Before │ After     │ Status   │
  ├──────────────────────────────┼────────┼───────────┼──────────┤
  │ src/utils/parser.py          │ 92%    │ 92%       │ ✅ Good  │
  │ src/models/user.py           │ 85%    │ 85%       │ ✅ Good  │
  │ src/routes/users.py          │ 68%    │ 79%       │ ✅ Fixed │
  │ src/utils/helpers.py         │ 0%     │ 95%       │ ✅ Fixed │
  └──────────────────────────────┴────────┴───────────┴──────────┘

  Remaining Uncovered Lines:
  - src/routes/users.py: Lines 102-108 (admin-only branch — no admin test fixtures)
```

---

### Section 7: Impact Analysis

```
═══════════════════════════════════════════════════════
  IMPACT ANALYSIS
═══════════════════════════════════════════════════════

  Files Changed: 8 (by developer) + 4 (by auto-fix) = 12 total
  Modules Affected: 3 (utils, models, routes)

  Dependency Chain:
  src/utils/parser.py
    ← imported by: src/routes/api.py, src/services/import_service.py
    ← which affects: /api/import endpoint, /api/parse endpoint

  src/models/user.py
    ← imported by: src/routes/users.py, src/routes/admin.py
    ← which affects: /api/users/*, /api/admin/users/*

  Auto-Fix Impact:
  - SQL injection fix in users.py: affects /api/users endpoint (safer, same behavior)
  - Error handling in users.py: affects /api/users POST (500→409 for duplicates)
  - New tests: no production impact (test files only)

  High-Risk Areas:
  - User authentication flow (user model changed)
  - Data import pipeline (parser changed)
```

---

### Section 8: Risk Score

```
═══════════════════════════════════════════════════════
  RISK ASSESSMENT
═══════════════════════════════════════════════════════

  Overall Risk: MEDIUM ⚠️

  Factors:
  ┌────────────────────────────────┬───────┬────────┐
  │ Factor                         │ Score │ Weight │
  ├────────────────────────────────┼───────┼────────┤
  │ Files changed                  │ 12    │ Low    │
  │ Lines changed                  │ 198   │ Low    │
  │ Critical path touched          │ Yes   │ High   │
  │ Test coverage of changes       │ 88%   │ Low    │
  │ New dependencies added         │ 0     │ Low    │
  │ Database changes               │ No    │ Low    │
  │ Auth/security code changed     │ Yes   │ High   │
  │ Public API surface changed     │ No    │ Low    │
  │ Security issues auto-fixed     │ 1     │ Medium │
  │ Tests auto-fixed               │ 2     │ Low    │
  └────────────────────────────────┴───────┴────────┘

  Risk Score: 7/20 → MEDIUM
```

**Risk score scale:**
| Score | Level | Meaning |
|-------|-------|---------|
| 0–4 | LOW | Routine change, auto-fixed cleanly, push with confidence |
| 5–9 | MEDIUM | Notable change, auto-fixes applied, worth a quick review |
| 10–14 | HIGH | Significant change, review auto-fixes carefully before push |
| 15–20 | CRITICAL | Major change, senior review recommended even after auto-fix |

---

### Section 9: Recommendations & Next Steps

```
═══════════════════════════════════════════════════════
  RECOMMENDATIONS
═══════════════════════════════════════════════════════

  Before pushing (if any):
  {If NEEDS YOUR INPUT}: □ Resolve {N} items in Section 2 above
  {If GO/WARNINGS}:      ✅ Nothing — all clear to push

  Quick review suggested (not blocking):
  □ Verify SQL injection fix in src/routes/users.py looks correct
  □ Verify generated tests in tests/test_helpers.py match your intent
  □ Check auto-generated error messages match your project's style

  After pushing (optional improvements):
  □ Add admin test fixtures to cover remaining uncovered lines
  □ Consider adding E2E tests for the data import flow
  □ The lodash import in data.ts could be tree-shaken for smaller bundle

  Suggested reviewer focus areas:
  □ User model changes — impacts authentication
  □ Parser changes — impacts data import pipeline
═══════════════════════════════════════════════════════
```

---

## How Claude Should Generate This Report

1. **Collect all findings** from Layers 1–6 (stored during each layer's execution)
2. **Collect all auto-fix records** from Layer 7 (Category A and Category B)
3. **Collect all Category C items** (things that need developer input)
4. **Calculate the risk score** using the formula above
5. **Determine the verdict:**
   - Zero Category C + all tests pass → GO (or GO WITH WARNINGS if non-blocking items)
   - Any Category C items → NEEDS YOUR INPUT
   - Stop conditions hit → NO-GO
6. **Format the report** using the structure above
7. **Present to the user** with verdict FIRST, then NEEDS YOUR INPUT section, then everything else
8. **After presenting the report**, proceed to Layer 9 — update the learning log with any new patterns, fix approaches, or edge cases discovered during this run (see `09-learning-log.md`). Mention in the report footer: "📚 Learning log updated: {N} new patterns added" (or "No new patterns" if nothing new was found)

---

## Report Delivery

Claude should present the report in this order:
1. **Verdict** (one line — GO, WARNINGS, NEEDS YOUR INPUT, or NO-GO)
2. **NEEDS YOUR INPUT section** (if any Category C items — this is FIRST)
3. **Executive summary** (the numbers)
4. **Auto-fix summary** (what was already fixed — both A and B)
5. **Full detailed report** (remaining sections)

**Ending messages by verdict:**

If the verdict is **GO**, end with:
> "All checks passed. All {N} issues were auto-fixed and verified. The code is ready to push. Shall I proceed with git add, commit, and push?"

If **GO WITH WARNINGS**, end with:
> "All {N} issues were auto-fixed and verified. There are {W} non-blocking suggestions for improvement. The code is safe to push. Shall I proceed?"

If **NEEDS YOUR INPUT**, end with:
> "All but {C} issues were auto-fixed ({N} total fixes applied). I need your decision on {C} item(s) above — just tell me which option for each (e.g., '#1: A, #2: B'), and I'll apply the fixes, re-verify, and we're done."

If **NO-GO**, end with:
> "A critical stop condition was detected: {description}. This must be resolved before the code can be pushed. {specific guidance for the stop condition}"

---

## After Developer Provides Input (NEEDS YOUR INPUT flow)

When the developer picks options for Category C items:

1. **Apply each chosen fix** immediately
2. **Re-run the FULL verification suite** (lint, format, type check, all tests)
3. **Update the report** — move resolved items from Section 2 to Section 4
4. **If all clean:** change verdict to **GO** and present updated summary
5. **If new issues appear:** report them (this is rare but possible if a chosen fix introduces a new problem)

```
═══════════════════════════════════════════════════════
  UPDATED VERDICT: GO ✅
  
  Your inputs resolved all {C} items:
  - Input #1: Secret removed, placeholder added ✅
  - Input #2: Applied Option B (fixed test) ✅
  - Input #3: Applied Option A (upgraded + fixed 3 files) ✅
  
  Re-verification: ALL TESTS PASS ✅
  
  Ready to push. Shall I proceed with git add, commit, and push?
═══════════════════════════════════════════════════════
```
