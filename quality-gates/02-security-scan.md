# Layer 2 — Security & Secrets Scanning

## Purpose

Prevent secrets, credentials, and known vulnerabilities from entering version control. This layer is **non-negotiable** — security scanning always runs. Most security issues are auto-fixed (Category A and B), with only secret rotation and breaking dependency upgrades requiring developer input (Category C).

---

## What to Check

### 2.1 Hardcoded Secrets Detection

Scan every file being committed for patterns that look like secrets.

#### Patterns to Detect

**API Keys & Tokens:**
```
# Generic API key patterns
[aA][pP][iI][-_]?[kK][eE][yY]\s*[:=]\s*['"][A-Za-z0-9_\-]{16,}['"]
[aA][pP][iI][-_]?[sS][eE][cC][rR][eE][tT]\s*[:=]\s*['"][A-Za-z0-9_\-]{16,}['"]

# AWS
AKIA[0-9A-Z]{16}
aws_secret_access_key\s*=\s*.+

# Google
AIza[0-9A-Za-z_\-]{35}

# GitHub
gh[pousr]_[A-Za-z0-9_]{36,}

# Slack
xox[bporas]-[0-9a-zA-Z-]+

# Stripe
sk_live_[0-9a-zA-Z]{24,}
rk_live_[0-9a-zA-Z]{24,}

# JWT / Bearer tokens
eyJ[A-Za-z0-9_\-]+\.eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+

# Generic token/secret assignment
[tT][oO][kK][eE][nN]\s*[:=]\s*['"][A-Za-z0-9_\-]{20,}['"]
[sS][eE][cC][rR][eE][tT]\s*[:=]\s*['"][A-Za-z0-9_\-]{16,}['"]
[pP][aA][sS][sS][wW][oO][rR][dD]\s*[:=]\s*['"][^'"]{8,}['"]
```

**Connection Strings & URLs with Credentials:**
```
# Database connection strings
(mysql|postgres|postgresql|mongodb|redis|amqp):\/\/[^:]+:[^@]+@
Server=.*;Password=.*
Data Source=.*;Password=.*

# URLs with embedded credentials
https?:\/\/[^:]+:[^@]+@[^\s'"]+
```

**Private Keys & Certificates:**
```
-----BEGIN (RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----
-----BEGIN CERTIFICATE-----
```

#### Files to Always Flag
These files should NEVER be in version control:
- `.env`, `.env.*` (except `.env.example` with placeholder values)
- `*.pem`, `*.key`, `*.p12`, `*.pfx` (private keys/certs)
- `credentials.json`, `service-account*.json`
- `*.keystore`, `*.jks`
- `id_rsa`, `id_ed25519` (SSH keys)
- `.htpasswd`
- `wp-config.php` with real credentials

#### How Claude Should Scan

1. **Read each file** being checked (staged files, or all changed files)
2. **Apply regex patterns** above to file contents
3. **Check entropy** — strings with high entropy (randomness) near keywords like `key`, `secret`, `token`, `password` are likely secrets
4. **Check .gitignore** — verify that `.env`, key files, etc. are listed in `.gitignore`
5. **Check for missing .gitignore entries** — recommend additions if sensitive file patterns aren't ignored

---

### 2.2 Dependency Vulnerability Scanning

Check all project dependencies for known security vulnerabilities (CVEs).

#### Python
```bash
# pip-audit (recommended)
pip-audit --format=json
# Or safety
safety check --json
# Or from requirements file directly
pip-audit -r requirements.txt --format=json
```

#### JavaScript / TypeScript
```bash
npm audit --json
# Or with yarn:
yarn audit --json
```

#### .NET
```bash
dotnet list package --vulnerable --format json
```

#### Go
```bash
govulncheck ./...
```

#### Rust
```bash
cargo audit --json
```

**Severity mapping:**
| CVE Severity | Action |
|-------------|--------|
| CRITICAL | Block push — must fix or document exception |
| HIGH | Block push — must fix or document exception |
| MEDIUM | Warning — fix recommended before push |
| LOW | Info — fix when convenient |

---

### 2.3 Insecure Code Patterns

Scan code for patterns that introduce security vulnerabilities.

#### Python
```python
# SQL Injection — string formatting in queries
cursor.execute(f"SELECT * FROM users WHERE id = {user_id}")  # BAD
cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))  # GOOD

# Command Injection
os.system(f"echo {user_input}")  # BAD
subprocess.run(["echo", user_input])  # GOOD

# Insecure deserialization
pickle.loads(untrusted_data)  # BAD — use json.loads instead

# Hardcoded temp credentials in code
DEBUG = True  # In production settings files — flag for review

# Weak cryptography
import md5  # BAD — use hashlib.sha256 or bcrypt
hashlib.md5(password)  # BAD for passwords
```

#### JavaScript / TypeScript
```javascript
// XSS — innerHTML with user input
element.innerHTML = userInput;  // BAD — use textContent
dangerouslySetInnerHTML={{ __html: userInput }}  // BAD — sanitize first

// eval and similar
eval(userCode);  // BAD
new Function(userCode);  // BAD
setTimeout(userString, 0);  // BAD when string

// SQL Injection
db.query(`SELECT * FROM users WHERE id = ${userId}`);  // BAD
db.query('SELECT * FROM users WHERE id = $1', [userId]);  // GOOD

// Insecure cookie settings
res.cookie('session', token);  // BAD — missing httpOnly, secure, sameSite
```

#### .NET / C#
```csharp
// SQL Injection
cmd.CommandText = $"SELECT * FROM Users WHERE Id = {userId}";  // BAD
cmd.Parameters.AddWithValue("@id", userId);  // GOOD

// XSS
Html.Raw(userInput);  // BAD — use Html.Encode

// Insecure crypto
MD5.Create();  // BAD for passwords
SHA1.Create();  // BAD for security-critical
```

---

### 2.4 License Compliance

Check that dependency licenses are compatible with the project's license.

#### Python
```bash
pip-licenses --format=json --with-urls
```

#### JavaScript
```bash
npx license-checker --json
```

**Licenses to flag for review:**
- GPL (may require your code to also be GPL)
- AGPL (network use triggers copyleft)
- SSPL (Server Side Public License)
- Unknown/No License (cannot legally use)

---

## How Claude Should Execute This Layer

1. **Scan all files for secrets** — apply every pattern above
2. **Check .gitignore** — verify sensitive patterns are excluded
3. **Run dependency vulnerability scan** for detected stack(s)
4. **Scan for insecure code patterns** relevant to the stack(s)
5. **Check license compliance** if tools are available
6. **Classify findings by fix category:**
   - **Category A (auto-fix)**: Missing .gitignore entries, missing security headers
   - **Category B (auto-fix with analysis)**: SQL injection, XSS, command injection, weak crypto, insecure cookies, hardcoded secrets (removal + env var), insecure deserialization
   - **Category C (needs input)**: Secret rotation at provider, breaking dependency upgrades, license compliance decisions
   - **IMMEDIATE STOP**: Production private keys, malware patterns, obfuscated code → halt all checks, alert user
7. **Record all findings** for the report
8. **If CRITICAL issues found**: stop further checks, alert user immediately
9. **Otherwise**: proceed to Layer 3

---

## Auto-Fix Rules for This Layer

This layer's findings feed into Layer 7 (Auto-Fix) with these categories:

### Category A — AUTO-FIX (always safe):
- Missing `.gitignore` entries → append automatically
- Missing security headers in framework config → add standard headers

### Category B — AUTO-FIX WITH ANALYSIS (Claude reads code, applies safe fix):
- **SQL injection** → rewrite to parameterized queries (well-known, safe transformation)
- **Command injection** → rewrite `os.system()` to `subprocess.run()` with list args
- **XSS (innerHTML)** → replace with `textContent` or add `DOMPurify.sanitize()`
- **Insecure deserialization** → replace `pickle.loads` with `json.loads` (or flag if pickle is structurally needed)
- **Weak crypto** → upgrade `md5`/`sha1` to `bcrypt` (passwords) or `sha256` (hashing)
- **Insecure cookies** → add `httpOnly`, `secure`, `sameSite` flags
- **Bare eval()** → rewrite to safe alternative based on context (e.g., `JSON.parse` for data parsing)
- **Hardcoded secrets** → remove from code, replace with `os.environ["KEY_NAME"]` or `config.get("KEY_NAME")`, add placeholder to `.env.example`

### Category C — NEEDS YOUR INPUT (cannot auto-fix):
- **Secret rotation** → Claude removes the secret from code (Category B above), but the developer must rotate the key at the provider's dashboard. Claude cannot log into external accounts.
- **Dependency vulnerabilities (CRITICAL/HIGH CVEs)** → upgrading may break functionality across multiple files. Claude presents options: upgrade + fix all affected files, pin to safe patch version, or skip with tech debt note.
- **License compliance** → legal decisions require human judgment. Claude flags the issue with the specific license and affected packages.

### How the flow works:
1. Layer 2 **detects** all security issues and classifies them (A, B, or C)
2. Layer 7 **applies** Category A and B fixes automatically
3. Layer 8 **reports** Category C items with clear options for the developer
4. Everything that CAN be fixed automatically, WILL be fixed automatically
