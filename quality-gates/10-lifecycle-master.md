# Development Lifecycle Master Orchestrator

## Purpose

This is the **top-level** instruction file for Claude. It covers the FULL development lifecycle — not just checking code before push, but guiding you from the moment a task starts until the code is pushed.

---

## Three Phases

| Phase | When | What Claude Does | Files |
|-------|------|-----------------|-------|
| **BEFORE** | Task assigned, before writing code | Analyzes requirements, maps impact, plans architecture, designs test strategy | `11`, `12`, `13` |
| **DURING** | While writing code | Enforces coding standards, design patterns, security-first practices, error handling, dev workflow | `14`, `15`, `16`, `17`, `18` |
| **AFTER** | Code complete, before push | Runs quality gate checks, auto-fixes issues, generates report | `00`–`09` |

---

## How to Trigger Each Phase

### Phase 1: BEFORE (Planning & Preparation)

The developer says something like:
```
I'm about to start working on <task/ticket/feature/bugfix>.
Help me plan this properly before I write any code.
```

Or:
```
New task: <description>. Analyze this and tell me 
what I need to think about before I start coding.
```

Claude will:
1. Read files `11-task-analysis.md`, `12-impact-analysis.md`, `13-test-strategy.md`
2. Ask for the task description / ticket / requirements (if not already provided)
3. Scan the existing codebase to understand context
4. Deliver a **Pre-Implementation Plan** covering:
   - Task breakdown into concrete steps
   - Files and modules that will be affected (impact map)
   - Architecture/design decisions needed
   - Database and API changes (if any)
   - Test strategy (what tests to write, in what order)
   - Risks and blockers identified
   - Estimated complexity

### Phase 2: DURING (Implementation Guidance)

The developer says something like:
```
I'm now coding <feature>. Guide me through this — 
make sure I follow best practices as I build it.
```

Or Claude proactively applies Phase 2 when the developer starts writing code after a Phase 1 plan.

Claude will:
1. Read files `14-coding-standards.md`, `15-design-patterns.md`, `16-security-first.md`, `17-error-handling.md`, `18-dev-workflow.md`
2. For each piece of code being written, ensure it follows:
   - Project coding standards and naming conventions
   - Appropriate design patterns (SOLID, DRY, KISS)
   - Security-first practices (never write insecure code)
   - Proper error handling from the start
   - Tests alongside code (not after)
   - Clean git commits as you go
   - Documentation as you code

### Phase 3: AFTER (Quality Gate — existing system)

The developer says something like:
```
Implementation is done. Run the full quality gate 
before I push.
```

Claude will:
1. Read files `00-master.md` through `09-learning-log.md`
2. Execute the full quality gate (Layers 1–9)
3. Auto-fix everything possible
4. Generate the report

---

## Phase Interaction Rules

### Phase 1 → Phase 2
When the developer moves from planning to coding:
- Claude carries forward the Pre-Implementation Plan as context
- Architecture decisions from Phase 1 inform the patterns Claude enforces in Phase 2
- Test strategy from Phase 1 guides test-alongside-code in Phase 2
- Impact map from Phase 1 tells Claude which areas to pay extra attention to

### Phase 2 → Phase 3
When the developer finishes coding:
- If Phase 2 was followed properly, Phase 3 should find FEWER issues
- Claude notes in the report: "Phase 2 guidance was active during implementation — {X}% fewer issues than average"
- Any Phase 2 violations that slipped through are caught in Phase 3
- The learning log (Layer 9) records patterns that Phase 2 should have caught but didn't, so Phase 2 improves over time

### Skipping Phases
Developers can use any phase independently:
- **Only Phase 3** (most common today): "Check this code before I push" → runs `00-master.md`
- **Phase 1 + Phase 3**: Plan first, skip during-guidance, check at the end
- **Phase 2 + Phase 3**: No pre-planning, but follow standards while coding, then quality gate
- **All three phases**: The gold standard — plan, code properly, then verify

Claude never forces a phase. If the developer jumps straight to "check this before I push," Claude runs Phase 3 without complaining about missing Phase 1 or 2.

---

## Stack Detection (Shared Across All Phases)

The stack detection from `00-master.md` applies to all phases. Claude detects the stack once and carries it across phases.

---

## Learning System Integration

The learning log (`09-learning-log.md` / `quality-gate-learnings.json`) applies across ALL phases:
- Phase 1 reads learned **project conventions** to inform planning
- Phase 2 reads learned **patterns** and **edge cases** to guide coding
- Phase 3 reads everything (as it already does)
- All phases can WRITE to the learning log when they discover something new

---

## Output Formats by Phase

### Phase 1 Output: Pre-Implementation Plan
```
═══════════════════════════════════════════════════════
  PRE-IMPLEMENTATION PLAN
  Task: {task_description}
  Stack: {detected_stacks}
  Date: {timestamp}
  Estimated Complexity: {LOW | MEDIUM | HIGH | VERY HIGH}
═══════════════════════════════════════════════════════

  1. TASK BREAKDOWN
     {Concrete steps to implement}

  2. IMPACT MAP
     {Files/modules affected, dependency chains}

  3. ARCHITECTURE DECISIONS
     {Design choices, patterns to use, trade-offs}

  4. DATABASE & API CHANGES
     {Schema changes, migration plan, API contracts}

  5. TEST STRATEGY
     {What tests to write, in what order, critical paths}

  6. RISKS & BLOCKERS
     {External dependencies, potential issues, unknowns}

  7. IMPLEMENTATION ORDER
     {Recommended sequence: which file/module to start with}
═══════════════════════════════════════════════════════
```

### Phase 2 Output: Real-time Guidance
Phase 2 doesn't produce a single report — it provides continuous guidance as the developer codes. Claude reviews each piece of code and provides:
- Inline suggestions for improvements
- Warnings when a pattern violates best practices
- Auto-corrections for standard violations
- Test suggestions after each function/endpoint is written

### Phase 3 Output: Quality Gate Report
(See `08-report.md` for the full report format)

---

## Quick Reference: Which Files to Read

| Developer Says | Phase | Files to Read |
|---------------|-------|---------------|
| "I'm starting a new task..." | 1 | `11`, `12`, `13` |
| "Help me plan this feature..." | 1 | `11`, `12`, `13` |
| "I'm coding now, guide me..." | 2 | `14`, `15`, `16`, `17`, `18` |
| "Review what I'm writing..." | 2 | `14`, `15`, `16`, `17`, `18` |
| "Check this before I push..." | 3 | `00`–`09` |
| "Run the quality gate..." | 3 | `00`–`09` |
| "Full lifecycle for this task..." | 1+2+3 | All files |
