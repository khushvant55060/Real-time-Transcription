# Phase 2, Layer 4 — Error Handling Patterns

## Purpose

Handle every failure gracefully — no silent swallowing, no cryptic crashes, no leaked internals. Code should **fail predictably**, log meaningfully, and recover when possible. Claude enforces these patterns **while you code** so errors don't become production incidents.

---

## Rule 0: The Error Handling Philosophy

```
1. Errors are NOT exceptional — they are expected. Plan for them.
2. Fail FAST — detect problems as early as possible.
3. Fail LOUD — never swallow errors silently.
4. Fail SAFE — leave the system in a consistent state.
5. Fail INFORMATIVELY — tell the developer (in logs) and the user (in messages)
   exactly what they need, and nothing more.
```

---

## Standard 1: Exception Hierarchy

### 1.1 Create Application-Specific Exceptions

```python
# RULE: Never raise generic Exception. Create a hierarchy for your app.

# Base exception for the application
class AppError(Exception):
    """Base error for the application. All custom errors inherit from this."""
    def __init__(self, message: str, code: str = "INTERNAL_ERROR", 
                 status_code: int = 500, details: dict | None = None):
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)

# Domain errors (business rule violations)
class ValidationError(AppError):
    def __init__(self, message: str, field: str | None = None):
        super().__init__(message, code="VALIDATION_ERROR", status_code=400,
                        details={"field": field} if field else {})

class NotFoundError(AppError):
    def __init__(self, resource: str, identifier: str):
        super().__init__(
            f"{resource} not found: {identifier}",
            code="NOT_FOUND", status_code=404,
            details={"resource": resource, "identifier": identifier}
        )

class ConflictError(AppError):
    def __init__(self, message: str):
        super().__init__(message, code="CONFLICT", status_code=409)

class ForbiddenError(AppError):
    def __init__(self, message: str = "You don't have permission for this action"):
        super().__init__(message, code="FORBIDDEN", status_code=403)

class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication required"):
        super().__init__(message, code="UNAUTHORIZED", status_code=401)

# Infrastructure errors
class ExternalServiceError(AppError):
    def __init__(self, service: str, message: str):
        super().__init__(
            f"External service error ({service}): {message}",
            code="EXTERNAL_SERVICE_ERROR", status_code=502,
            details={"service": service}
        )

class DatabaseError(AppError):
    def __init__(self, message: str):
        super().__init__(message, code="DATABASE_ERROR", status_code=500)
```

```typescript
// TypeScript equivalent
class AppError extends Error {
  constructor(
    message: string,
    public readonly code: string = 'INTERNAL_ERROR',
    public readonly statusCode: number = 500,
    public readonly details: Record<string, unknown> = {}
  ) {
    super(message);
    this.name = this.constructor.name;
  }
}

class NotFoundError extends AppError {
  constructor(resource: string, identifier: string) {
    super(`${resource} not found: ${identifier}`, 'NOT_FOUND', 404, {
      resource,
      identifier,
    });
  }
}

class ValidationError extends AppError {
  constructor(message: string, field?: string) {
    super(message, 'VALIDATION_ERROR', 400, field ? { field } : {});
  }
}
```

---

## Standard 2: Try/Catch Patterns

### 2.1 The Rules of Try/Catch

```
RULES:
1. Catch SPECIFIC exceptions, not bare except/catch
2. Keep try blocks SMALL — only the line that can throw
3. NEVER use try/catch for flow control
4. ALWAYS do something meaningful in the catch block
5. Re-raise or wrap if you can't handle it at this level
```

```python
# BAD — bare except, swallows everything silently
try:
    result = process_order(order)
except:
    pass

# BAD — catches too broadly, hides bugs
try:
    user = get_user(user_id)
    orders = get_user_orders(user.id)
    total = calculate_total(orders)
    send_summary_email(user.email, total)
except Exception as e:
    logger.error(f"Something went wrong: {e}")
    return None

# GOOD — specific catches, meaningful handling
def get_user_order_summary(user_id: str) -> OrderSummary:
    try:
        user = user_repo.find_by_id(user_id)
    except DatabaseError as e:
        logger.error("Database error fetching user", extra={"user_id": user_id, "error": str(e)})
        raise ExternalServiceError("database", "Failed to fetch user data")

    if not user:
        raise NotFoundError("User", user_id)

    try:
        orders = order_repo.find_by_user(user.id)
    except DatabaseError as e:
        logger.error("Database error fetching orders", extra={"user_id": user_id, "error": str(e)})
        raise ExternalServiceError("database", "Failed to fetch order data")

    return OrderSummary(user=user, orders=orders, total=sum(o.amount for o in orders))
```

### 2.2 The "Catch-Wrap-Throw" Pattern

```python
# When you catch a low-level error, wrap it in a domain-level error.
# This keeps implementation details from leaking up the stack.

class PaymentService:
    def charge(self, amount: Money, payment_method: PaymentMethod) -> PaymentResult:
        try:
            result = self.stripe_client.charges.create(
                amount=amount.cents,
                currency=amount.currency,
                source=payment_method.token,
            )
            return PaymentResult(success=True, transaction_id=result.id)
        except stripe.error.CardError as e:
            # Expected business error — wrap with context
            raise PaymentDeclinedError(reason=e.user_message)
        except stripe.error.RateLimitError:
            # Infrastructure error — wrap and log
            logger.warning("Stripe rate limit hit")
            raise ExternalServiceError("stripe", "Payment processor is busy, please retry")
        except stripe.error.StripeError as e:
            # Unexpected Stripe error — wrap, log details internally
            logger.error("Unexpected Stripe error", extra={"error": str(e), "type": type(e).__name__})
            raise ExternalServiceError("stripe", "Payment processing failed")
        # Let truly unexpected errors (TypeError, etc.) propagate naturally
```

---

## Standard 3: Error Responses in APIs

### 3.1 Consistent Error Response Format

```python
# RULE: ALL API errors follow the same JSON structure.

# Standard error response
{
    "error": {
        "code": "VALIDATION_ERROR",        # machine-readable error code
        "message": "Email format is invalid",  # human-readable message
        "details": {                        # optional additional context
            "field": "email",
            "value": "not-an-email",
            "constraint": "Must be a valid email address"
        }
    },
    "request_id": "req_abc123"             # for support/debugging
}

# Global error handler (FastAPI)
from fastapi import Request
from fastapi.responses import JSONResponse

@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
            "request_id": request.state.request_id,
        }
    )

@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    # Log the FULL error internally
    logger.exception("Unexpected error", extra={"request_id": request.state.request_id})
    
    # Return a SAFE message to the client — no internal details
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred. Please try again.",
            },
            "request_id": request.state.request_id,
        }
    )
```

### 3.2 Never Leak Internal Details

```python
# BAD — leaks stack trace, file paths, database schema
{
    "error": "sqlalchemy.exc.IntegrityError: (psycopg2.errors.UniqueViolation) 
    duplicate key value violates unique constraint \"users_email_key\"
    DETAIL: Key (email)=(user@example.com) already exists.
    [SQL: INSERT INTO users (id, email, name) VALUES (%(id)s, %(email)s, %(name)s)]"
}

# GOOD — user gets what they need, internal details stay in logs
{
    "error": {
        "code": "CONFLICT",
        "message": "An account with this email already exists",
        "details": {
            "field": "email"
        }
    }
}
```

---

## Standard 4: Logging Best Practices

### 4.1 What to Log

```
LOG THESE (always):
✅ Request received (method, path, user_id — NOT body with sensitive data)
✅ Request completed (status code, duration)
✅ Authentication failures (user identifier, IP, reason)
✅ Authorization failures (user, resource, action attempted)
✅ Business-critical actions (order created, payment processed, user deleted)
✅ External service calls (service, duration, success/failure)
✅ Errors with full context (error type, message, relevant IDs)
✅ Startup and shutdown events

NEVER LOG THESE:
❌ Passwords or password hashes
❌ API keys, tokens, secrets
❌ Credit card numbers, SSNs, PII
❌ Full request/response bodies (may contain sensitive data)
❌ Session tokens or cookies
❌ Health check requests (they create noise)
```

### 4.2 Structured Logging

```python
import logging
import json
from datetime import datetime, timezone

# RULE: Use structured logging (JSON) in production.
# Human-readable logs are for development only.

class StructuredLogger:
    def __init__(self, name: str):
        self.logger = logging.getLogger(name)

    def _log(self, level: str, message: str, **kwargs):
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "message": message,
            "service": "my-app",
            **kwargs,
        }
        getattr(self.logger, level.lower())(json.dumps(entry))

    def info(self, message: str, **kwargs):
        self._log("INFO", message, **kwargs)

    def error(self, message: str, **kwargs):
        self._log("ERROR", message, **kwargs)

    def warning(self, message: str, **kwargs):
        self._log("WARNING", message, **kwargs)

# Usage
logger = StructuredLogger("order_service")

logger.info("Order created",
    order_id="ord_123",
    user_id="usr_456",
    total_cents=5000,
    item_count=3,
)

logger.error("Payment failed",
    order_id="ord_123",
    user_id="usr_456",
    error_code="card_declined",
    payment_provider="stripe",
    # NOT: card_number, cvv, etc.
)
```

### 4.3 Log Levels

```
DEBUG   — Detailed diagnostic information (development only)
INFO    — Normal business events (order created, user logged in)
WARNING — Something unexpected but handled (retry succeeded, rate limit approaching)
ERROR   — Something failed and needs attention (payment failed, DB timeout)
CRITICAL— System is unusable (can't connect to DB, out of disk space)

RULES:
- Production should run at INFO level minimum
- DEBUG should NEVER be enabled in production (performance + data leak risk)
- Every ERROR should be actionable — if you can't act on it, it's a WARNING
- Don't log the same error at multiple levels as it propagates up
```

---

## Standard 5: Retry & Circuit Breaker Patterns

### 5.1 Retry with Exponential Backoff

```python
import time
import random
from functools import wraps

def retry_with_backoff(max_retries: int = 3, base_delay: float = 1.0,
                        max_delay: float = 60.0, retryable_exceptions: tuple = (Exception,)):
    """Retry with exponential backoff and jitter."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except retryable_exceptions as e:
                    last_exception = e
                    if attempt == max_retries:
                        break
                    # Exponential backoff with jitter
                    delay = min(base_delay * (2 ** attempt), max_delay)
                    jitter = random.uniform(0, delay * 0.1)
                    logger.warning(f"Retry {attempt + 1}/{max_retries} for {func.__name__}",
                                   extra={"delay": delay + jitter, "error": str(e)})
                    time.sleep(delay + jitter)
            raise last_exception
        return wrapper
    return decorator

# Usage
@retry_with_backoff(max_retries=3, retryable_exceptions=(ConnectionError, TimeoutError))
def call_external_api(endpoint: str, data: dict) -> dict:
    response = requests.post(endpoint, json=data, timeout=10)
    response.raise_for_status()
    return response.json()
```

### 5.2 Circuit Breaker

```python
import time
from enum import Enum

class CircuitState(Enum):
    CLOSED = "closed"      # normal operation
    OPEN = "open"          # failing — reject calls immediately
    HALF_OPEN = "half_open"  # testing if service recovered

class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, recovery_timeout: float = 30.0):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.state = CircuitState.CLOSED
        self.last_failure_time = 0

    def call(self, func, *args, **kwargs):
        if self.state == CircuitState.OPEN:
            if time.time() - self.last_failure_time > self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
            else:
                raise ExternalServiceError("circuit_breaker", 
                    "Service temporarily unavailable — circuit breaker open")

        try:
            result = func(*args, **kwargs)
            if self.state == CircuitState.HALF_OPEN:
                self.state = CircuitState.CLOSED
                self.failure_count = 0
            return result
        except Exception as e:
            self.failure_count += 1
            self.last_failure_time = time.time()
            if self.failure_count >= self.failure_threshold:
                self.state = CircuitState.OPEN
                logger.error("Circuit breaker opened",
                             extra={"failures": self.failure_count})
            raise

# Usage
stripe_circuit = CircuitBreaker(failure_threshold=5, recovery_timeout=30)

def process_payment(amount, token):
    return stripe_circuit.call(stripe.Charge.create, amount=amount, source=token)
```

---

## Standard 6: Graceful Degradation

```python
# RULE: When a non-critical service fails, degrade gracefully.
# Don't let an analytics failure break checkout.
# Don't let a recommendation engine failure block the product page.

class ProductPage:
    def render(self, product_id: str) -> dict:
        # Critical — fail if this fails
        product = self.product_service.get(product_id)

        # Non-critical — degrade gracefully
        try:
            recommendations = self.recommendation_service.get_similar(product_id)
        except ExternalServiceError:
            logger.warning("Recommendations unavailable", extra={"product_id": product_id})
            recommendations = []  # empty list, page still works

        try:
            reviews = self.review_service.get_reviews(product_id)
        except ExternalServiceError:
            logger.warning("Reviews unavailable", extra={"product_id": product_id})
            reviews = None  # template shows "Reviews temporarily unavailable"

        # Fire-and-forget — don't even wait
        try:
            self.analytics_service.track_view(product_id)
        except Exception:
            pass  # analytics failure should NEVER affect user experience

        return {
            "product": product,
            "recommendations": recommendations,
            "reviews": reviews,
        }
```

---

## Standard 7: Resource Cleanup

### 7.1 Context Managers / Finally Blocks

```python
# RULE: ALWAYS clean up resources — connections, files, locks, temp files.
# Use context managers (with) in Python, try-with-resources in Java,
# using in C#, defer in Go.

# GOOD — context manager guarantees cleanup
async def export_report(query: str) -> str:
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
    try:
        async with db.acquire() as connection:  # connection always returned to pool
            async with connection.transaction():  # transaction always committed/rolled back
                rows = await connection.fetch(query)
                writer = csv.writer(temp_file)
                writer.writerows(rows)
                temp_file.close()
                return await upload_to_storage(temp_file.name)
    finally:
        os.unlink(temp_file.name)  # temp file always cleaned up
```

```go
// Go — defer for cleanup
func processFile(path string) error {
    f, err := os.Open(path)
    if err != nil {
        return fmt.Errorf("opening file: %w", err)
    }
    defer f.Close() // always closes, even on panic

    lock, err := acquireLock(path)
    if err != nil {
        return fmt.Errorf("acquiring lock: %w", err)
    }
    defer lock.Release() // always releases

    // ... process file ...
    return nil
}
```

---

## How Claude Enforces This During Phase 2

While the developer is writing code, Claude:

1. **Flags bare except/catch** — requires specific exception types (Category A auto-fix)
2. **Flags empty catch blocks** — `except: pass` is almost always a bug
3. **Flags error message leaks** — stack traces, file paths, SQL in API responses
4. **Checks resource cleanup** — flags open files/connections without context managers
5. **Suggests retry patterns** — for external service calls without retry logic
6. **Checks error response format** — ensures consistent structure across all endpoints
7. **Checks logging** — flags missing error logging or sensitive data in logs
8. **Suggests circuit breakers** — for critical external dependencies

**Key principle:** Every error path should be intentionally designed, not accidentally discovered in production.
