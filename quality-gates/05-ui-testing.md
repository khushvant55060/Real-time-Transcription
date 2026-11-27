# Layer 5 — UI & Component Testing

## Purpose

Verify that UI components render correctly, respond to user interaction, meet accessibility standards, and haven't regressed visually. Applies only to projects with a frontend/UI layer.

---

## Applicability Check

**Run this layer only if the project has a UI layer.** Detect by looking for:
- React: `react`, `react-dom` in package.json; `.jsx`/`.tsx` files with component returns
- Angular: `@angular/core` in package.json; `.component.ts` files
- Vue: `vue` in package.json; `.vue` files
- Svelte: `svelte` in package.json; `.svelte` files
- Django templates: `templates/` directory with `.html` files using `{% %}` tags
- Flask/Jinja: `templates/` directory with `.html` files using `{{ }}` tags
- .NET Razor: `.cshtml` or `.razor` files
- Plain HTML/CSS: `.html` files with `<script>` or `<link>` to CSS

**If no UI layer is detected:** skip this layer entirely, note in report as "Not Applicable — no UI layer detected."

---

## What to Check

### 5.1 Component Rendering Tests

Verify that components render without crashing.

#### React (Jest + React Testing Library)
```bash
# Run component tests
npx jest --testPathPattern="components" --coverage
# Or all tests that use @testing-library/react
npx jest --coverage
```

**What to verify in existing tests:**
- Components render without throwing errors
- Conditional rendering works (show/hide based on props or state)
- Loading states render correctly
- Error states render correctly
- Empty states render correctly

**What to flag in component code (without tests):**
```jsx
// Missing error boundary
<DataTable data={data} />  // What if data is undefined/null?

// Unsafe optional chaining
{user.profile.name}  // Should be {user?.profile?.name}

// Missing key in lists
{items.map(item => <Item {...item} />)}  // Missing key prop

// Hardcoded strings (should be i18n if project uses it)
<button>Submit</button>  // Check if project uses react-intl, i18next, etc.
```

#### Vue
```bash
npx vitest run --coverage
# Or
npx jest --config jest.config.js --coverage
```

#### Angular
```bash
ng test --watch=false --code-coverage --browsers=ChromeHeadless
```

---

### 5.2 Interaction Testing

Verify that user interactions work correctly.

**What to check in test files:**
- Click handlers fire and produce expected results
- Form inputs accept and validate user input
- Form submission works (success and error paths)
- Navigation/routing works after user actions
- Modals/dialogs open and close correctly
- Dropdown/select components work
- Keyboard interactions work (Enter to submit, Escape to close)

**What to flag if NOT tested:**
- New event handlers added without tests
- New forms without validation tests
- New navigation routes without tests

---

### 5.3 Accessibility (a11y) Checks

Accessibility is not optional — it's a legal requirement in many jurisdictions and always good practice.

#### Automated Checks (can run without browser)

```bash
# React with jest-axe
# Check if jest-axe is in devDependencies
npx jest --testPathPattern="a11y|accessibility"

# ESLint plugin for JSX accessibility
npx eslint --rule 'jsx-a11y/*: error' src/
```

**What Claude should check manually in component code:**

**Images:**
```jsx
// BAD — missing alt text
<img src={photo} />
// GOOD
<img src={photo} alt="User profile photo" />
// GOOD — decorative image
<img src={divider} alt="" role="presentation" />
```

**Form elements:**
```jsx
// BAD — input without label
<input type="text" placeholder="Email" />
// GOOD
<label htmlFor="email">Email</label>
<input id="email" type="text" placeholder="Email" />
// ALSO GOOD
<input type="text" aria-label="Email address" placeholder="Email" />
```

**Interactive elements:**
```jsx
// BAD — click handler on non-interactive element
<div onClick={handleClick}>Click me</div>
// GOOD
<button onClick={handleClick}>Click me</button>
// Or if div is needed:
<div role="button" tabIndex={0} onClick={handleClick} onKeyDown={handleKeyDown}>Click me</div>
```

**Color contrast:**
- Text on colored backgrounds must meet WCAG AA ratio (4.5:1 for normal text, 3:1 for large text)
- Claude can check CSS/styled-components for color values and calculate contrast ratios

**ARIA attributes:**
- `aria-label` on icon-only buttons
- `aria-hidden="true"` on decorative elements
- `role` attributes where semantic HTML isn't used
- `aria-live` regions for dynamic content updates
- `aria-expanded` on expandable sections

---

### 5.4 Visual Regression Detection

Check for unintended visual changes.

#### If visual regression tools are set up:
```bash
# Percy
npx percy exec -- npx jest --testPathPattern="visual"
# Chromatic (Storybook)
npx chromatic --project-token=$CHROMATIC_TOKEN
# Playwright visual comparison
npx playwright test --grep @visual
```

#### If no visual regression tools exist:

Claude should check for CSS/style changes that could cause visual regressions:
- Changes to global CSS files (`global.css`, `reset.css`, `variables.css`, `theme.*`)
- Changes to shared component styles (Button, Card, Layout, etc.)
- Changes to CSS custom properties / design tokens
- Removal of CSS classes that are still referenced in HTML/JSX
- Z-index changes (can cause overlapping issues)
- Position changes (absolute/fixed/sticky)
- Display/flex/grid changes in layout components
- Media query changes (can break responsiveness)
- Font-size, line-height, margin, padding changes in shared components

**Flag for review:** any CSS change to a shared/global file should be reviewed for visual impact across the app.

---

### 5.5 Responsive Design Checks

If the project has responsive design:

**Check for:**
- Media queries exist for major breakpoints (mobile, tablet, desktop)
- No fixed-width containers that would break on small screens
- Images have `max-width: 100%` or use responsive image techniques
- Font sizes use relative units (`rem`, `em`) not fixed `px` for body text
- Touch targets are at least 44x44px for mobile
- No horizontal scroll on common viewport widths

---

## How Claude Should Execute This Layer

1. **Check if UI layer exists** — if not, skip and note in report
2. **Run existing component tests** — capture pass/fail
3. **Run existing interaction tests** — capture pass/fail
4. **Run accessibility checks** (automated + manual code review)
5. **Check for visual regression risk** (CSS/style changes)
6. **Check responsive design patterns** in changed files
7. **Classify findings:**
   - **ERROR**: Component tests failing, critical a11y violations (missing alt, no form labels)
   - **WARNING**: Missing tests for new components, potential visual regressions, minor a11y issues
   - **INFO**: Responsive improvement suggestions, non-critical a11y enhancements
8. **Record all findings** for the report
9. **Proceed to Layer 6**

---

## Auto-Fix Capabilities

| Issue | Auto-Fixable? | How |
|-------|--------------|-----|
| Missing `alt` on images | YES | Add `alt=""` for decorative, flag others for description |
| Missing `key` prop in lists | YES | Add `key={item.id}` or `key={index}` |
| Click handler on `<div>` | YES | Convert to `<button>` or add `role` + `tabIndex` + keyboard handler |
| Missing `htmlFor` on labels | YES | Add matching `htmlFor` and `id` |
| Missing component test file | YES | Generate test stub with render check |
| Failing component tests | NO | Report with error details |
| Visual regressions | NO | Report which CSS changes are risky |

---

## If No Tests Exist

If the project has UI components but zero component tests:
1. **Do not block** push
2. **Run manual a11y checks** on component code
3. **Report** the absence of tests as a HIGH priority recommendation
4. **Offer to generate** test stubs for all components in changed files
5. **Proceed to Layer 6**
