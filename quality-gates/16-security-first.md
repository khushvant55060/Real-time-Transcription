# Phase 2, Layer 3 — Security-First Coding

## Purpose

Build security into every line of code from the start — not as an afterthought. The quality gate (Phase 3) catches what slips through, but the goal is **nothing slips through**. Claude enforces these practices **while you write code**, treating every input as hostile and every output as potentially leaked.

---

## Rule 0: The Security Mindset

```
ASSUME:
- Every user input is an attack
- Every API caller is unauthorized until proven otherwise
- Every secret will be leaked unless explicitly protected
- Every dependency has vulnerabilities
- Every error message is a recon tool for attackers

NEVER ASSUME:
- "Only internal users will call this"
- "The frontend already validates this"
- "Nobody would think to try that"
- "We're behind a firewall so it's fine"
```

---

## Standard 1: Input Validation & Sanitization

### 1.1 Validate Everything, Trust Nothing

```
RULE: ALL input from outside the trust boundary must be validated.
"Outside" includes: HTTP requests, file uploads, database reads,
API responses, message queues, environment variables, CLI arguments.
```

```python
# Python — using Pydantic for validation
from pydantic import BaseModel, Field, validator, EmailStr
from typing import Optional
import re

class CreateUserRequest(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=100)
    age: int = Field(ge=13, le=150)
    role: str = Field(default="viewer")
    bio: Optional[str] = Field(default=None, max_length=500)

    @validator("name")
    def name_must_be_clean(cls, v):
        # Strip HTML/script tags
        cleaned = re.sub(r'<[^>]+>', '', v)
        if cleaned != v:
            raise ValueError("HTML tags not allowed in name")
        return cleaned.strip()

    @validator("role")
    def role_must_be_valid(cls, v):
        allowed = {"viewer", "editor", "admin"}
        if v not in allowed:
            raise ValueError(f"Role must be one of: {allowed}")
        return v
```

```javascript
// TypeScript — using Zod for validation
import { z } from 'zod';

const CreateUserSchema = z.object({
  email: z.string().email().max(255),
  name: z.string().min(1).max(100)
    .transform(val => val.replace(/<[^>]+>/g, '').trim()),
  age: z.number().int().min(13).max(150),
  role: z.enum(['viewer', 'editor', 'admin']).default('viewer'),
  bio: z.string().max(500).optional(),
});

type CreateUserRequest = z.infer<typeof CreateUserSchema>;

// In controller
app.post('/users', (req, res) => {
  const result = CreateUserSchema.safeParse(req.body);
  if (!result.success) {
    return res.status(400).json({ errors: result.error.flatten() });
  }
  // result.data is typed AND validated
});
```

### 1.2 SQL Injection Prevention

```
RULE: NEVER concatenate user input into SQL queries. EVER.
Use parameterized queries or an ORM. No exceptions.
```

```python
# CRITICAL VULNERABILITY — SQL injection
cursor.execute(f"SELECT * FROM users WHERE email = '{email}'")
cursor.execute("SELECT * FROM users WHERE email = '%s'" % email)
cursor.execute("SELECT * FROM users WHERE email = '" + email + "'")

# SAFE — parameterized query
cursor.execute("SELECT * FROM users WHERE email = %s", (email,))

# SAFE — ORM (SQLAlchemy)
user = session.query(User).filter(User.email == email).first()

# SAFE — query builder
user = db.table("users").where("email", "=", email).first()
```

```javascript
// CRITICAL VULNERABILITY
db.query(`SELECT * FROM users WHERE email = '${email}'`);

// SAFE — parameterized
db.query('SELECT * FROM users WHERE email = $1', [email]);

// SAFE — ORM (Prisma)
const user = await prisma.user.findUnique({ where: { email } });

// SAFE — query builder (Knex)
const user = await knex('users').where({ email }).first();
```

### 1.3 XSS Prevention

```
RULE: Encode all user-generated content before rendering in HTML.
Use framework auto-escaping. Never use innerHTML with user data.
```

```javascript
// CRITICAL VULNERABILITY — raw HTML injection
element.innerHTML = userComment;
document.write(userData);

// In React — dangerouslySetInnerHTML with unsanitized input
<div dangerouslySetInnerHTML={{ __html: userInput }} />

// SAFE — React auto-escapes by default
<div>{userComment}</div>

// SAFE — if HTML is needed, sanitize first
import DOMPurify from 'dompurify';
<div dangerouslySetInnerHTML={{ __html: DOMPurify.sanitize(userInput) }} />
```

### 1.4 Command Injection Prevention

```
RULE: NEVER pass user input to shell commands.
Use library functions or parameterized commands.
```

```python
# CRITICAL VULNERABILITY — command injection
import os
os.system(f"convert {user_filename} output.png")
subprocess.call(f"grep {search_term} /var/log/app.log", shell=True)

# SAFE — use library functions
from PIL import Image
img = Image.open(validated_filepath)  # no shell involved

# SAFE — if shell is needed, use parameterized form
import subprocess
subprocess.run(["grep", search_term, "/var/log/app.log"], check=True)
# Note: no shell=True, arguments as a list
```

### 1.5 Path Traversal Prevention

```
RULE: NEVER use user input directly in file paths.
Validate, sanitize, and restrict to allowed directories.
```

```python
import os

# CRITICAL VULNERABILITY — path traversal
def get_file(filename):
    return open(f"/uploads/{filename}").read()
    # attacker sends: ../../etc/passwd

# SAFE — validate and restrict
UPLOAD_DIR = os.path.realpath("/uploads")

def get_file(filename: str) -> bytes:
    # Remove any path separators
    safe_name = os.path.basename(filename)
    
    # Resolve the full path
    full_path = os.path.realpath(os.path.join(UPLOAD_DIR, safe_name))
    
    # Verify it's still within the upload directory
    if not full_path.startswith(UPLOAD_DIR):
        raise ValueError("Invalid file path")
    
    if not os.path.exists(full_path):
        raise FileNotFoundError("File not found")
    
    return open(full_path, "rb").read()
```

---

## Standard 2: Authentication & Authorization

### 2.1 Password Handling

```
RULES:
- NEVER store passwords in plain text
- NEVER implement your own hashing — use bcrypt, argon2, or scrypt
- NEVER log passwords, tokens, or secrets
- ALWAYS hash passwords server-side, never client-only
- ALWAYS use a unique salt per password (bcrypt does this automatically)
```

```python
# Python — using bcrypt
import bcrypt

def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode(), salt).decode()

def verify_password(plain_password: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain_password.encode(), hashed.encode())

# NEVER do this:
hashed = hashlib.md5(password.encode()).hexdigest()    # broken
hashed = hashlib.sha256(password.encode()).hexdigest()  # no salt, too fast
```

### 2.2 Token Management

```python
# JWT best practices
import jwt
from datetime import datetime, timedelta, timezone

SECRET_KEY = os.environ["JWT_SECRET"]  # from environment, NEVER hardcoded
ALGORITHM = "HS256"

def create_access_token(user_id: str, role: str) -> str:
    payload = {
        "sub": user_id,
        "role": role,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=15),  # SHORT lived
        "jti": str(uuid.uuid4()),  # unique token ID for revocation
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def verify_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise AuthError("Token expired")
    except jwt.InvalidTokenError:
        raise AuthError("Invalid token")

# Token rules:
# - Access tokens: 15 minutes max
# - Refresh tokens: 7 days max, stored securely, rotated on use
# - NEVER store tokens in localStorage (XSS vulnerable)
# - Use httpOnly, secure, sameSite cookies for web apps
```

### 2.3 Authorization Checks

```python
# RULE: Check authorization at EVERY access point, not just the UI.
# The API must enforce permissions independently of the frontend.

# BAD — checking role only in the route decorator
@app.route("/admin/users")
@require_role("admin")
def list_users():
    return db.get_all_users()

# The underlying service has NO protection — anything can call it.

# GOOD — authorization at the service layer too
class UserService:
    def list_all_users(self, requesting_user: User) -> list[User]:
        if not requesting_user.has_permission("users.list"):
            raise ForbiddenError("Not authorized to list users")
        return self.user_repo.find_all()

    def get_user(self, requesting_user: User, target_user_id: str) -> User:
        # Users can view themselves; admins can view anyone
        if requesting_user.id != target_user_id and not requesting_user.is_admin:
            raise ForbiddenError("Not authorized to view this user")
        return self.user_repo.find_by_id(target_user_id)

    def delete_user(self, requesting_user: User, target_user_id: str) -> None:
        if not requesting_user.has_permission("users.delete"):
            raise ForbiddenError("Not authorized to delete users")
        if target_user_id == requesting_user.id:
            raise BadRequestError("Cannot delete your own account")
        self.user_repo.delete(target_user_id)
```

---

## Standard 3: Secrets Management

### 3.1 Never Hardcode Secrets

```
RULE: Secrets NEVER appear in source code. EVER.
Not in config files, not in comments, not "just for testing."

Secrets include:
- API keys, tokens, passwords
- Database connection strings with credentials
- Encryption keys, JWT secrets
- OAuth client secrets
- Webhook signing secrets
- Third-party service credentials
```

```python
# CRITICAL — hardcoded secrets
API_KEY = "sk-1234567890abcdef"
DATABASE_URL = "postgresql://admin:password123@localhost/mydb"
JWT_SECRET = "my-super-secret-key"

# SAFE — from environment variables
import os

API_KEY = os.environ["API_KEY"]
DATABASE_URL = os.environ["DATABASE_URL"]
JWT_SECRET = os.environ["JWT_SECRET"]

# SAFER — with validation and defaults for non-sensitive values
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    api_key: str                              # required, no default
    database_url: str                         # required, no default
    jwt_secret: str                           # required, no default
    debug: bool = False                       # safe default
    log_level: str = "INFO"                   # safe default
    max_connections: int = 10                 # safe default

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

settings = Settings()
```

### 3.2 .gitignore Requirements

```gitignore
# MUST be in .gitignore — Claude adds these if missing

# Environment files
.env
.env.local
.env.*.local
.env.production
.env.staging

# Credentials
*.pem
*.key
*.p12
*.pfx
credentials.json
service-account.json
*-credentials.json

# IDE secrets
.idea/
.vscode/settings.json

# OS files
.DS_Store
Thumbs.db

# Dependencies
node_modules/
__pycache__/
*.pyc
venv/
.venv/

# Build outputs
dist/
build/
*.egg-info/
```

---

## Standard 4: API Security

### 4.1 Rate Limiting

```python
# RULE: Every public API endpoint MUST have rate limiting.

# Python (FastAPI with slowapi)
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

@app.post("/api/login")
@limiter.limit("5/minute")  # strict for auth endpoints
async def login(request: Request):
    ...

@app.get("/api/users")
@limiter.limit("100/minute")  # reasonable for data endpoints
async def list_users(request: Request):
    ...

@app.post("/api/forgot-password")
@limiter.limit("3/hour")  # very strict for sensitive operations
async def forgot_password(request: Request):
    ...
```

### 4.2 CORS Configuration

```python
# BAD — allows everything
app.add_middleware(CORSMiddleware, allow_origins=["*"])

# GOOD — explicit allowed origins
ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,  # ["https://app.example.com"]
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
```

### 4.3 Security Headers

```python
# Every HTTP response should include these headers
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-XSS-Protection": "0",  # Disable — use CSP instead
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Content-Security-Policy": "default-src 'self'; script-src 'self'",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}

@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    for header, value in SECURITY_HEADERS.items():
        response.headers[header] = value
    return response
```

---

## Standard 5: Data Protection

### 5.1 Sensitive Data Handling

```python
# RULE: Mask sensitive data in logs, errors, and API responses

import re

# Log sanitizer
SENSITIVE_PATTERNS = [
    (re.compile(r'password["\s:=]+["\']?[\w!@#$%^&*]+', re.I), 'password=***'),
    (re.compile(r'token["\s:=]+["\']?[\w\-.]+', re.I), 'token=***'),
    (re.compile(r'api[_-]?key["\s:=]+["\']?[\w\-.]+', re.I), 'api_key=***'),
    (re.compile(r'\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b'), '****-****-****-****'),
    (re.compile(r'bearer\s+[\w\-.]+', re.I), 'Bearer ***'),
]

def sanitize_log_message(message: str) -> str:
    for pattern, replacement in SENSITIVE_PATTERNS:
        message = pattern.sub(replacement, message)
    return message

# API response filtering
class UserResponse(BaseModel):
    id: str
    name: str
    email: str
    # NEVER include in responses:
    # - password_hash
    # - internal_id
    # - security_questions
    # - full SSN / credit card
    # - session tokens
```

### 5.2 Encryption

```python
# RULE: Encrypt sensitive data at rest, not just in transit.

from cryptography.fernet import Fernet

# Key management
ENCRYPTION_KEY = os.environ["ENCRYPTION_KEY"]  # generated once with Fernet.generate_key()
cipher = Fernet(ENCRYPTION_KEY)

def encrypt_sensitive_field(value: str) -> str:
    """Encrypt PII or sensitive data before storing in database."""
    return cipher.encrypt(value.encode()).decode()

def decrypt_sensitive_field(encrypted_value: str) -> str:
    """Decrypt when needed for processing."""
    return cipher.decrypt(encrypted_value.encode()).decode()

# USE FOR:
# - PII (social security numbers, government IDs)
# - Financial data (credit card numbers, bank accounts)
# - Health data (medical records)
# - Personal contact details stored long-term
```

---

## Standard 6: Dependency Security

### 6.1 Dependency Rules

```
RULES:
1. Pin exact versions in production (requirements.txt, package-lock.json)
2. Review new dependencies before adding — check:
   - Maintenance activity (last commit, open issues)
   - Download count / popularity
   - Known vulnerabilities (npm audit, pip-audit, safety)
   - License compatibility
3. Minimize dependencies — don't add a package for one utility function
4. Run vulnerability scans regularly (npm audit, pip-audit, safety check)
5. Update dependencies regularly — stale deps = known vulns
```

```bash
# Check for known vulnerabilities
npm audit                    # JavaScript
pip-audit                    # Python
dotnet list package --vulnerable  # .NET
go list -m -json all | nancy sleuth  # Go
cargo audit                  # Rust
```

---

## How Claude Enforces This During Phase 2

While the developer is writing code, Claude:

1. **Blocks SQL injection** — flags any string concatenation in queries (Category A auto-fix)
2. **Blocks hardcoded secrets** — flags any string that looks like a key/token (Category A auto-fix → move to env var)
3. **Requires input validation** — flags endpoints/handlers that use raw request data
4. **Checks auth patterns** — flags routes without authorization checks
5. **Checks rate limiting** — flags public API endpoints without rate limits
6. **Checks error messages** — flags error responses that leak internal details
7. **Checks .gitignore** — adds missing entries for sensitive files
8. **Checks dependencies** — flags packages with known vulnerabilities

**Key principle:** Security is not a layer you add later. Every function that handles external data must be secure from the start.
