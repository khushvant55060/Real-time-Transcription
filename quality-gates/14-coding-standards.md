# Phase 2, Layer 1 — Coding Standards & Conventions

## Purpose

Write code that is consistent, readable, and maintainable from the first line. These are not "nice to have" — they are the baseline that every professional codebase must meet. Claude enforces these standards **while you code**, not after.

---

## Rule 0: Detect Project Conventions First

Before applying generic standards, Claude scans the existing codebase to detect the project's OWN conventions:

```
SCAN FOR:
1. Existing linter config (.eslintrc, .flake8, pyproject.toml, .editorconfig)
2. Existing formatting config (.prettierrc, black config, rustfmt.toml)
3. Naming patterns used in existing code
4. File/folder organization patterns
5. Import ordering style already in use
6. Comment style and documentation patterns
7. Test file naming and organization

RULE: Project conventions ALWAYS override generic standards.
If the project uses camelCase for Python variables (unusual but it happens),
Claude follows camelCase — consistency within the project beats external rules.
```

---

## Standard 1: Naming Conventions

### 1.1 Universal Rules (All Languages)

```
NAMES MUST:
✅ Be descriptive — reader understands purpose without comments
✅ Be pronounceable — you should be able to discuss code verbally
✅ Be searchable — unique enough to grep for
✅ Reveal intent — WHY it exists, not WHAT it is

NAMES MUST NOT:
❌ Be single letters (except loop counters i, j, k and coordinates x, y, z)
❌ Use abbreviations (usr, mgr, btn — write user, manager, button)
❌ Use type prefixes (strName, iCount, bIsActive — this is not 1990s Hungary)
❌ Use generic names (data, info, temp, stuff, thing, item, result)
❌ Use negatives (isNotActive → isActive, disableNotification → enableNotification)
```

### 1.2 Python Conventions

```python
# Variables and functions: snake_case
user_name = "John"
def calculate_total_price(items, tax_rate):
    pass

# Classes: PascalCase
class UserProfile:
    pass

class OrderService:
    pass

# Constants: UPPER_SNAKE_CASE
MAX_RETRY_COUNT = 3
DEFAULT_PAGE_SIZE = 20
API_BASE_URL = "https://api.example.com"

# Private methods/attributes: single underscore prefix
class UserService:
    def _validate_email(self, email):  # internal use only
        pass

# Module-level "constants" that are really config
DATABASE_URL = os.environ["DATABASE_URL"]

# Boolean variables: use is_, has_, can_, should_
is_active = True
has_permission = False
can_edit = user.role == "admin"
should_retry = attempt_count < MAX_RETRY_COUNT
```

### 1.3 JavaScript / TypeScript Conventions

```javascript
// Variables and functions: camelCase
const userName = "John";
function calculateTotalPrice(items, taxRate) {}

// Classes and Components: PascalCase
class UserProfile {}
function UserProfileCard({ user }) {}  // React component

// Constants: UPPER_SNAKE_CASE
const MAX_RETRY_COUNT = 3;
const API_BASE_URL = "https://api.example.com";

// Interfaces/Types (TypeScript): PascalCase with descriptive names
interface UserProfile {
  id: string;
  name: string;
  email: string;
}
type OrderStatus = "pending" | "processing" | "shipped" | "delivered";

// Event handlers: handle + Event
function handleClick() {}
function handleFormSubmit(event) {}
function handleUserProfileUpdate(userId, data) {}

// Boolean variables: is, has, can, should
const isLoading = true;
const hasPermission = false;
const canEdit = user.role === "admin";

// Enums (TypeScript): PascalCase name, PascalCase values
enum UserRole {
  Admin = "admin",
  Editor = "editor",
  Viewer = "viewer",
}
```

### 1.4 .NET / C# Conventions

```csharp
// Public members: PascalCase
public class UserService
{
    public string FirstName { get; set; }
    public void CalculateTotalPrice() { }
}

// Private fields: _camelCase with underscore prefix
private readonly ILogger _logger;
private int _retryCount;

// Parameters and local variables: camelCase
public void CreateUser(string userName, string email)
{
    var userProfile = new UserProfile();
}

// Interfaces: I prefix
public interface IUserRepository { }
public interface IOrderService { }

// Constants: PascalCase
public const int MaxRetryCount = 3;

// Async methods: Async suffix
public async Task<User> GetUserAsync(int id) { }
public async Task SaveChangesAsync() { }
```

### 1.5 Go Conventions

```go
// Exported (public): PascalCase
func CalculateTotalPrice(items []Item, taxRate float64) float64 { }
type UserProfile struct { }

// Unexported (private): camelCase
func validateEmail(email string) error { }
type orderService struct { }

// Interfaces: -er suffix for single-method
type Reader interface { Read(p []byte) (n int, err error) }
type UserRepository interface { }

// Constants: PascalCase for exported, camelCase for unexported
const MaxRetryCount = 3
const defaultPageSize = 20

// Acronyms: all caps (URL, HTTP, ID)
func GetUserByID(id string) (*User, error) { }
type HTTPClient struct { }
var apiURL string
```

---

## Standard 2: File & Folder Organization

### 2.1 General Rules

```
EVERY PROJECT SHOULD HAVE:
├── src/ or app/        — application source code
├── tests/              — all test files (mirroring src structure)
├── config/             — configuration files
├── docs/               — documentation
├── scripts/            — utility scripts (deploy, seed, etc.)
├── .gitignore          — always present, always comprehensive
├── README.md           — project overview, setup instructions
└── {package manifest}  — requirements.txt, package.json, etc.

RULES:
- One module/class per file (with rare exceptions for small related classes)
- File names match the primary class/function they export
- Test files mirror source file structure (src/services/user.py → tests/services/test_user.py)
- No business logic in route/controller files — delegate to services
- No database queries outside of repository/model files
- Configuration separate from code (use env vars, config files)
```

### 2.2 Python Project Structure

```
project/
├── src/ or app/
│   ├── __init__.py
│   ├── main.py                 — entry point
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py         — all configuration, reads from env
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py             — User model
│   │   └── order.py            — Order model
│   ├── services/
│   │   ├── __init__.py
│   │   ├── user_service.py     — business logic for users
│   │   └── order_service.py    — business logic for orders
│   ├── routes/ or api/
│   │   ├── __init__.py
│   │   ├── user_routes.py      — HTTP handlers (thin — delegates to services)
│   │   └── order_routes.py
│   ├── repositories/
│   │   ├── __init__.py
│   │   └── user_repository.py  — database access
│   ├── schemas/ or serializers/
│   │   ├── __init__.py
│   │   └── user_schema.py      — request/response shapes
│   └── utils/
│       ├── __init__.py
│       └── helpers.py           — shared utilities
├── tests/
│   ├── conftest.py              — shared fixtures
│   ├── test_user_service.py
│   ├── test_order_service.py
│   └── integration/
│       └── test_user_api.py
├── migrations/ or alembic/
├── requirements.txt
├── pyproject.toml
└── README.md
```

### 2.3 JavaScript / TypeScript Project Structure

```
project/
├── src/
│   ├── index.ts                 — entry point
│   ├── config/
│   │   └── index.ts             — configuration
│   ├── models/
│   │   ├── user.model.ts
│   │   └── order.model.ts
│   ├── services/
│   │   ├── user.service.ts
│   │   └── order.service.ts
│   ├── controllers/ or routes/
│   │   ├── user.controller.ts
│   │   └── order.controller.ts
│   ├── middleware/
│   │   ├── auth.middleware.ts
│   │   └── error.middleware.ts
│   ├── types/
│   │   └── index.ts             — shared TypeScript types
│   └── utils/
│       └── helpers.ts
├── tests/ or __tests__/
│   ├── setup.ts
│   ├── user.service.test.ts
│   └── integration/
│       └── user.api.test.ts
├── package.json
├── tsconfig.json
└── README.md

React / Next.js additions:
├── src/
│   ├── components/
│   │   ├── common/              — shared components (Button, Modal, etc.)
│   │   └── features/
│   │       └── user/
│   │           ├── UserProfile.tsx
│   │           ├── UserProfile.test.tsx
│   │           └── UserProfile.module.css
│   ├── hooks/
│   │   └── useAuth.ts
│   ├── contexts/
│   │   └── AuthContext.tsx
│   └── pages/ or app/
│       └── users/
│           └── [id]/
│               └── page.tsx
```

---

## Standard 3: Code Formatting Rules

### 3.1 Universal Rules

```
ALWAYS:
✅ Consistent indentation (spaces or tabs — NEVER mix)
✅ Max line length: 88-120 characters (configure per project)
✅ One blank line between functions
✅ Two blank lines between classes (Python) or major sections
✅ No trailing whitespace
✅ Files end with a newline
✅ UTF-8 encoding for all source files

NEVER:
❌ Commented-out code (delete it — git has history)
❌ TODO without a ticket/issue number (TODO(JIRA-123): not just TODO:)
❌ Magic numbers — use named constants
❌ Deep nesting (max 3 levels — refactor if deeper)
❌ Functions longer than ~50 lines (split into smaller functions)
❌ Files longer than ~500 lines (split into modules)
```

### 3.2 Tool Configuration

```
PYTHON: Use these in pyproject.toml:
[tool.black]
line-length = 88

[tool.ruff]
line-length = 88
select = ["E", "F", "W", "I", "N", "UP", "S", "B", "A", "C4", "SIM"]

[tool.isort]
profile = "black"

[tool.mypy]
strict = true

---

JAVASCRIPT/TYPESCRIPT: Use .prettierrc:
{
  "semi": true,
  "singleQuote": true,
  "tabWidth": 2,
  "trailingComma": "es5",
  "printWidth": 100
}

---

.NET: Use .editorconfig:
[*.cs]
indent_style = space
indent_size = 4
max_line_length = 120
```

---

## Standard 4: Import Organization

### 4.1 Import Ordering (All Languages)

```
Group imports in this order, with a blank line between groups:

1. Standard library / built-in modules
2. Third-party packages
3. Local application imports

Within each group: alphabetical order
```

### 4.2 Examples

```python
# Python
import os                           # 1. Standard library
import sys
from datetime import datetime

import requests                     # 2. Third-party
from fastapi import APIRouter
from sqlalchemy import Column

from app.models.user import User    # 3. Local
from app.services.auth import verify_token
```

```javascript
// JavaScript/TypeScript
import { useState, useEffect } from 'react';        // 1. Framework/built-in
import { useRouter } from 'next/router';

import axios from 'axios';                            // 2. Third-party
import { z } from 'zod';

import { UserProfile } from '@/components/UserProfile'; // 3. Local
import { useAuth } from '@/hooks/useAuth';
import { formatDate } from '@/utils/helpers';
```

---

## Standard 5: Comments & Documentation

### 5.1 When to Comment

```
COMMENT WHEN:
✅ WHY you're doing something non-obvious
✅ Business logic that isn't self-evident from code
✅ Workarounds with references to issues/tickets
✅ Complex algorithms with brief explanation
✅ Public API documentation (docstrings)

DON'T COMMENT:
❌ WHAT the code does (the code should say that)
❌ Obvious things: i += 1  # increment i
❌ Closing braces: } // end if  — use shorter functions instead
❌ Change history: // Modified by John on 2024-01-15 — git does this
```

### 5.2 Docstring Standards

```python
# Python — Google style docstrings
def calculate_shipping(weight: float, destination: str, express: bool = False) -> float:
    """Calculate shipping cost based on weight and destination.

    Uses the standard rate table for domestic shipments and
    the international surcharge table for foreign destinations.

    Args:
        weight: Package weight in kilograms.
        destination: Two-letter country code (e.g., "US", "GB").
        express: If True, applies express shipping multiplier.

    Returns:
        Shipping cost in USD, rounded to 2 decimal places.

    Raises:
        ValueError: If weight is negative or destination code is invalid.
        ShippingUnavailableError: If destination is in the restricted list.
    """
```

```javascript
/**
 * Calculate shipping cost based on weight and destination.
 *
 * Uses the standard rate table for domestic shipments and
 * the international surcharge table for foreign destinations.
 *
 * @param {number} weight - Package weight in kilograms
 * @param {string} destination - Two-letter country code (e.g., "US", "GB")
 * @param {boolean} [express=false] - If true, applies express shipping multiplier
 * @returns {number} Shipping cost in USD, rounded to 2 decimal places
 * @throws {Error} If weight is negative or destination is invalid
 */
function calculateShipping(weight, destination, express = false) { }
```

---

## Standard 6: Function & Method Design

### 6.1 Function Rules

```
RULES:
1. Single responsibility — a function does ONE thing
2. Max 3-4 parameters — use an object/class if more
3. No side effects in pure functions — same input = same output
4. Return early for error conditions — avoid deep nesting
5. Descriptive names — read like a sentence: getUserByEmail(), calculateTax()
```

### 6.2 Early Return Pattern

```python
# BAD — deeply nested
def process_order(order):
    if order is not None:
        if order.status == "pending":
            if order.items:
                if order.payment_verified:
                    # actual logic buried 4 levels deep
                    return fulfill_order(order)
                else:
                    return {"error": "Payment not verified"}
            else:
                return {"error": "No items"}
        else:
            return {"error": "Order not pending"}
    else:
        return {"error": "No order"}

# GOOD — early returns, flat structure
def process_order(order):
    if order is None:
        return {"error": "No order"}
    if order.status != "pending":
        return {"error": "Order not pending"}
    if not order.items:
        return {"error": "No items"}
    if not order.payment_verified:
        return {"error": "Payment not verified"}
    
    return fulfill_order(order)
```

### 6.3 Parameter Design

```python
# BAD — too many parameters
def create_user(first_name, last_name, email, phone, address_line1, 
                address_line2, city, state, zip_code, country, role, 
                is_active, send_welcome_email):
    pass

# GOOD — use a data class / model
@dataclass
class CreateUserRequest:
    first_name: str
    last_name: str
    email: str
    phone: str | None = None
    address: Address | None = None
    role: str = "viewer"
    is_active: bool = True
    send_welcome_email: bool = True

def create_user(request: CreateUserRequest) -> User:
    pass
```

---

## How Claude Enforces This During Phase 2

While the developer is writing code, Claude:

1. **Checks naming** — flags any variable, function, or class that violates conventions
2. **Checks file placement** — suggests correct location for new files
3. **Checks formatting** — applies formatter before saving
4. **Checks imports** — organizes imports correctly
5. **Checks function design** — flags functions that are too long, too many params, or deeply nested
6. **Checks comments** — suggests docstrings for public functions, removes obvious comments
7. **Auto-corrects** — most of these are Category A fixes applied immediately

**Key principle:** These standards are enforced while coding so they don't pile up for the quality gate to fix later.
