# Layer 6 — Browser & End-to-End (E2E) Testing

## Purpose

Test the application as a real user would — through a browser, navigating real pages, filling real forms, and verifying real outcomes. This catches integration bugs that unit and component tests miss.

---

## Applicability Check

**Run this layer only if the project is a web application** with pages users visit in a browser.

**Detect by looking for:**
- Web framework with templates/pages (Django, Flask, Next.js, ASP.NET, etc.)
- Build output directory (`build/`, `dist/`, `.next/`, `out/`, `wwwroot/`)
- E2E test directory (`e2e/`, `cypress/`, `tests/e2e/`, `playwright/`)
- E2E config files (`playwright.config.*`, `cypress.config.*`, `wdio.conf.*`)

**Skip if:** CLI tool, library, pure API (no HTML rendering), data pipeline, mobile app

---

## What to Check

### 6.1 Discover and Run Existing E2E Tests

#### Playwright (Recommended — Python and JS)
```bash
# JavaScript/TypeScript
npx playwright test --reporter=json
# Python
python -m pytest tests/e2e/ --tb=short -v
# With specific browser
npx playwright test --project=chromium
```

#### Cypress
```bash
npx cypress run --reporter json
# Or headless
npx cypress run --headless --browser chrome
```

#### Selenium
```bash
# Python
python -m pytest tests/selenium/ -v --tb=short
# Java
mvn test -Dtest=*SeleniumTest
```

#### .NET
```bash
dotnet test --filter "Category=E2E" --no-build
```

**If E2E tests exist:** run them all and capture results.
**If E2E tests don't exist:** proceed to manual checks below.

---

### 6.2 Critical User Flow Verification

For web applications, these flows should be tested (check which apply):

#### Authentication Flows
- [ ] Login with valid credentials → redirects to dashboard/home
- [ ] Login with invalid credentials → shows error message
- [ ] Logout → clears session, redirects to login
- [ ] Password reset flow (if exists)
- [ ] Session expiry handling

#### Navigation
- [ ] All main nav links work (not 404)
- [ ] Back button behavior is correct
- [ ] Deep linking works (direct URL to a page)
- [ ] Breadcrumbs are accurate (if present)

#### CRUD Operations
- [ ] Create: form submission creates the item, shows in list
- [ ] Read: list page loads, detail page loads, pagination works
- [ ] Update: edit form loads with current data, saves changes
- [ ] Delete: confirmation prompt, item removed from list

#### Forms
- [ ] Required field validation works (client-side)
- [ ] Server-side validation works (bypass client-side, still catches errors)
- [ ] File upload works (if applicable)
- [ ] Form doesn't double-submit on rapid clicks
- [ ] Success/error messages display correctly

#### What Claude should do:
1. Read the codebase to identify which flows exist
2. Check if each flow has E2E test coverage
3. For flows WITHOUT tests, flag them in the report
4. For flows WITH tests, verify they cover happy path AND error path

---

### 6.3 Cross-Browser Compatibility

**If Playwright or Cypress is set up with multiple browsers:**
```bash
# Playwright — run across browsers
npx playwright test --project=chromium
npx playwright test --project=firefox
npx playwright test --project=webkit
```

**If no multi-browser setup exists, Claude should check for:**
- CSS features with limited browser support (`gap` in older Safari, `container queries`, etc.)
- JavaScript APIs with limited support (`structuredClone`, `at()`, etc.)
- Check `browserslist` in package.json for target browsers
- Check for vendor prefixes where needed (`-webkit-`, `-moz-`)
- Check for polyfills if targeting older browsers

**Common issues to flag:**
```css
/* May not work in older Safari */
.container {
    display: flex;
    gap: 16px; /* Not supported in Safari < 14.1 */
}

/* Needs vendor prefix for older browsers */
.element {
    backdrop-filter: blur(10px); /* Needs -webkit- for Safari */
}
```

```javascript
// May not be available everywhere
const clone = structuredClone(obj); // Not in Node < 17 or older browsers
const last = array.at(-1); // Not in older browsers
```

---

### 6.4 Responsive Design Testing

**Verify at standard breakpoints:**

| Breakpoint | Width | Devices |
|-----------|-------|---------|
| Mobile S | 320px | Older iPhones |
| Mobile M | 375px | iPhone 12/13/14 |
| Mobile L | 425px | Large phones |
| Tablet | 768px | iPad |
| Laptop | 1024px | Small laptops |
| Desktop | 1440px | Standard monitors |

**What to check:**
- Navigation collapses to hamburger menu on mobile
- Tables scroll horizontally or reflow on small screens
- Images resize properly
- Text doesn't overflow containers
- Touch targets are large enough on mobile (44x44px minimum)
- Modal/dialog doesn't overflow viewport on mobile
- Forms are usable on mobile (input sizes, keyboard types)

**If Playwright is available:**
```bash
# Test at different viewports
npx playwright test --project="Mobile Chrome"
npx playwright test --project="Desktop Chrome"
```

---

### 6.5 Performance Baseline Checks

Check that changes don't significantly degrade page performance.

**Metrics to check (if tools are available):**

| Metric | Good | Needs Work | Poor |
|--------|------|------------|------|
| Largest Contentful Paint (LCP) | < 2.5s | 2.5-4.0s | > 4.0s |
| First Input Delay (FID) | < 100ms | 100-300ms | > 300ms |
| Cumulative Layout Shift (CLS) | < 0.1 | 0.1-0.25 | > 0.25 |
| Time to Interactive (TTI) | < 3.8s | 3.8-7.3s | > 7.3s |

**What Claude should check in code (no tools needed):**
- Large images without lazy loading (`loading="lazy"`)
- Synchronous scripts in `<head>` without `defer` or `async`
- Large bundle imports that could be code-split
- CSS/JS that blocks rendering
- Unoptimized images (no width/height set → layout shift)
- Missing `<meta name="viewport">` tag

```jsx
// BAD — imports entire library
import _ from 'lodash';
_.get(obj, 'path');
// GOOD — tree-shakeable import
import get from 'lodash/get';
get(obj, 'path');

// BAD — no lazy loading for below-fold image
<img src="large-photo.jpg" />
// GOOD
<img src="large-photo.jpg" loading="lazy" width="800" height="600" />

// BAD — blocking script
<script src="analytics.js"></script>
// GOOD
<script src="analytics.js" defer></script>
```

---

### 6.6 Error Page and Edge Case Checks

**Verify these pages/states exist and work:**
- 404 page (visit a non-existent URL)
- 500 error page (graceful error handling)
- Empty states (list page with no items)
- Loading states (skeleton screens or spinners)
- Offline handling (if PWA or offline-capable)
- Rate limiting response (if API has rate limits)

---

## How Claude Should Execute This Layer

1. **Check if the project is a web app** — if not, skip entirely
2. **Find E2E test framework** — Playwright, Cypress, Selenium, or none
3. **Run existing E2E tests** if they exist
4. **Identify critical user flows** by reading routes/pages
5. **Check cross-browser compatibility** in changed CSS/JS
6. **Review responsive design** in changed components
7. **Check performance patterns** in changed files
8. **Verify error pages/states** exist
9. **Classify findings:**
   - **ERROR**: E2E tests failing, critical flows broken
   - **WARNING**: Missing E2E tests for critical flows, browser compatibility issues, performance concerns
   - **INFO**: Responsive improvements, missing lazy loading, non-critical enhancements
10. **Record all findings** for the report
11. **Proceed to Layer 7 (Auto-Fix)**

---

## Auto-Fix Capabilities

| Issue | Auto-Fixable? | How |
|-------|--------------|-----|
| Missing `loading="lazy"` on images | YES | Add attribute to below-fold images |
| Missing `width`/`height` on images | Partial | Add if dimensions are determinable |
| Synchronous scripts | YES | Add `defer` attribute |
| Missing viewport meta tag | YES | Add standard viewport meta |
| Missing E2E test file | YES | Generate test stub with critical flow skeleton |
| Failing E2E tests | NO | Report with failure details and screenshots if available |
| Browser compatibility issues | NO | Report with suggested polyfills or alternatives |

---

## If No E2E Framework Exists

1. **Do not block** push
2. **Still run code-based checks** (performance patterns, browser compat, responsive CSS)
3. **Report** the absence as HIGH priority recommendation
4. **Recommend** Playwright (works for Python and JS projects, cross-browser)
5. **Offer to generate** initial E2E test file with critical flow skeletons
6. **Proceed to Layer 7**
