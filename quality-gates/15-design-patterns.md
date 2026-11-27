# Phase 2, Layer 2 — Design Patterns & SOLID Principles

## Purpose

Write code that is extensible, testable, and resistant to rot. These principles prevent the "works now, nightmare later" problem. Claude enforces these patterns **during coding** so architectural debt doesn't accumulate.

---

## SOLID Principles

### S — Single Responsibility Principle (SRP)

```
RULE: A class/module should have ONE reason to change.

ASK: "If I describe what this class does, do I use the word 'and'?"
If yes → split it.
```

```python
# BAD — UserService does authentication AND profile management AND email sending
class UserService:
    def authenticate(self, email, password): ...
    def update_profile(self, user_id, data): ...
    def send_welcome_email(self, user): ...
    def generate_report(self, user_id): ...

# GOOD — each class has one job
class AuthenticationService:
    def authenticate(self, email: str, password: str) -> AuthResult: ...
    def refresh_token(self, token: str) -> AuthResult: ...

class UserProfileService:
    def update_profile(self, user_id: str, data: ProfileUpdate) -> User: ...
    def get_profile(self, user_id: str) -> User: ...

class EmailService:
    def send_welcome_email(self, user: User) -> None: ...
    def send_notification(self, user: User, message: str) -> None: ...

class UserReportService:
    def generate_report(self, user_id: str) -> Report: ...
```

### O — Open/Closed Principle (OCP)

```
RULE: Open for extension, closed for modification.
Add new behavior by adding new code, not changing existing code.
```

```python
# BAD — adding a new discount type requires modifying this function
def calculate_discount(order, discount_type):
    if discount_type == "percentage":
        return order.total * 0.1
    elif discount_type == "fixed":
        return 10.0
    elif discount_type == "bogo":        # had to modify existing code
        return order.total * 0.5
    # every new type = another elif = risk of breaking existing logic

# GOOD — new discount types are new classes, existing code untouched
from abc import ABC, abstractmethod

class DiscountStrategy(ABC):
    @abstractmethod
    def calculate(self, order: Order) -> float: ...

class PercentageDiscount(DiscountStrategy):
    def __init__(self, rate: float):
        self.rate = rate
    def calculate(self, order: Order) -> float:
        return order.total * self.rate

class FixedDiscount(DiscountStrategy):
    def __init__(self, amount: float):
        self.amount = amount
    def calculate(self, order: Order) -> float:
        return min(self.amount, order.total)

class BogoDiscount(DiscountStrategy):  # NEW — no existing code touched
    def calculate(self, order: Order) -> float:
        return order.total * 0.5

def calculate_discount(order: Order, strategy: DiscountStrategy) -> float:
    return strategy.calculate(order)
```

### L — Liskov Substitution Principle (LSP)

```
RULE: Subtypes must be substitutable for their base types.
If code works with a base class, it must also work with any subclass
without knowing the difference.
```

```python
# BAD — Square violates LSP because setting width changes height
class Rectangle:
    def __init__(self, width, height):
        self.width = width
        self.height = height
    def area(self):
        return self.width * self.height

class Square(Rectangle):
    def __init__(self, side):
        super().__init__(side, side)
    @property
    def width(self):
        return self._width
    @width.setter
    def width(self, value):
        self._width = value
        self._height = value  # surprise! setting width changes height

# This breaks:
def test_area(rect: Rectangle):
    rect.width = 5
    rect.height = 10
    assert rect.area() == 50  # fails for Square!

# GOOD — use composition or separate abstractions
from abc import ABC, abstractmethod

class Shape(ABC):
    @abstractmethod
    def area(self) -> float: ...

class Rectangle(Shape):
    def __init__(self, width: float, height: float):
        self.width = width
        self.height = height
    def area(self) -> float:
        return self.width * self.height

class Square(Shape):
    def __init__(self, side: float):
        self.side = side
    def area(self) -> float:
        return self.side ** 2
```

### I — Interface Segregation Principle (ISP)

```
RULE: No client should be forced to depend on methods it doesn't use.
Many specific interfaces are better than one general-purpose interface.
```

```python
# BAD — one fat interface forces all implementations to have everything
class Worker(ABC):
    @abstractmethod
    def work(self): ...
    @abstractmethod
    def eat(self): ...
    @abstractmethod
    def sleep(self): ...
    @abstractmethod
    def receive_payment(self): ...

class Robot(Worker):
    def work(self): ...
    def eat(self): raise NotImplementedError  # robots don't eat
    def sleep(self): raise NotImplementedError  # robots don't sleep
    def receive_payment(self): raise NotImplementedError  # awkward

# GOOD — split into focused interfaces
class Workable(ABC):
    @abstractmethod
    def work(self): ...

class Feedable(ABC):
    @abstractmethod
    def eat(self): ...

class Payable(ABC):
    @abstractmethod
    def receive_payment(self): ...

class HumanWorker(Workable, Feedable, Payable):
    def work(self): ...
    def eat(self): ...
    def receive_payment(self): ...

class Robot(Workable):  # only implements what it actually does
    def work(self): ...
```

### D — Dependency Inversion Principle (DIP)

```
RULE: High-level modules should not depend on low-level modules.
Both should depend on abstractions.
```

```python
# BAD — high-level OrderService depends directly on low-level MySQLDatabase
class MySQLDatabase:
    def save(self, table, data): ...

class OrderService:
    def __init__(self):
        self.db = MySQLDatabase()  # tightly coupled — can't swap DB, can't test

    def create_order(self, order_data):
        self.db.save("orders", order_data)

# GOOD — both depend on an abstraction
class OrderRepository(ABC):
    @abstractmethod
    def save(self, order: Order) -> None: ...

class MySQLOrderRepository(OrderRepository):
    def save(self, order: Order) -> None:
        # MySQL-specific implementation
        ...

class MongoOrderRepository(OrderRepository):
    def save(self, order: Order) -> None:
        # MongoDB-specific implementation
        ...

class OrderService:
    def __init__(self, repository: OrderRepository):  # depends on abstraction
        self.repository = repository

    def create_order(self, order: Order) -> None:
        self.repository.save(order)

# Easy to swap, easy to test:
service = OrderService(MySQLOrderRepository())
test_service = OrderService(FakeOrderRepository())  # for tests
```

---

## Essential Design Patterns

### Pattern 1: Repository Pattern

```
USE WHEN: You need to separate data access from business logic.
BENEFIT: Business logic doesn't know or care about the database.
```

```python
# Repository interface
class UserRepository(ABC):
    @abstractmethod
    def find_by_id(self, user_id: str) -> User | None: ...
    
    @abstractmethod
    def find_by_email(self, email: str) -> User | None: ...
    
    @abstractmethod
    def save(self, user: User) -> User: ...
    
    @abstractmethod
    def delete(self, user_id: str) -> None: ...

# Concrete implementation
class SQLAlchemyUserRepository(UserRepository):
    def __init__(self, session: Session):
        self.session = session

    def find_by_id(self, user_id: str) -> User | None:
        return self.session.query(UserModel).filter_by(id=user_id).first()

    def find_by_email(self, email: str) -> User | None:
        return self.session.query(UserModel).filter_by(email=email).first()

    def save(self, user: User) -> User:
        model = UserModel(**user.dict())
        self.session.add(model)
        self.session.commit()
        return user

    def delete(self, user_id: str) -> None:
        self.session.query(UserModel).filter_by(id=user_id).delete()
        self.session.commit()

# Service uses repository — doesn't know about SQL
class UserService:
    def __init__(self, user_repo: UserRepository):
        self.user_repo = user_repo

    def get_user(self, user_id: str) -> User:
        user = self.user_repo.find_by_id(user_id)
        if not user:
            raise UserNotFoundError(user_id)
        return user
```

### Pattern 2: Service Layer Pattern

```
USE WHEN: Business logic is scattered across controllers/routes.
BENEFIT: Business rules in one place, controllers stay thin.
```

```python
# RULE: Controllers/routes are THIN — they only:
# 1. Parse the request
# 2. Call the service
# 3. Format the response

# Route (thin)
@router.post("/orders")
async def create_order(request: CreateOrderRequest, service: OrderService = Depends()):
    result = await service.create_order(request)
    return OrderResponse.from_domain(result)

# Service (all business logic lives here)
class OrderService:
    def __init__(self, order_repo: OrderRepository, inventory: InventoryService, 
                 email: EmailService, payment: PaymentService):
        self.order_repo = order_repo
        self.inventory = inventory
        self.email = email
        self.payment = payment

    async def create_order(self, request: CreateOrderRequest) -> Order:
        # Validate stock
        for item in request.items:
            if not await self.inventory.check_stock(item.product_id, item.quantity):
                raise InsufficientStockError(item.product_id)

        # Process payment
        payment_result = await self.payment.charge(request.payment_method, request.total)
        if not payment_result.success:
            raise PaymentFailedError(payment_result.error)

        # Create order
        order = Order.create(request)
        await self.order_repo.save(order)

        # Reserve inventory
        for item in request.items:
            await self.inventory.reserve(item.product_id, item.quantity)

        # Notify customer
        await self.email.send_order_confirmation(order)

        return order
```

### Pattern 3: Factory Pattern

```
USE WHEN: Object creation is complex or varies by type.
BENEFIT: Centralized creation logic, easy to extend.
```

```python
class NotificationFactory:
    _creators: dict[str, type] = {}

    @classmethod
    def register(cls, channel: str, creator: type):
        cls._creators[channel] = creator

    @classmethod
    def create(cls, channel: str, **kwargs) -> Notification:
        creator = cls._creators.get(channel)
        if not creator:
            raise ValueError(f"Unknown notification channel: {channel}")
        return creator(**kwargs)

# Register implementations
NotificationFactory.register("email", EmailNotification)
NotificationFactory.register("sms", SMSNotification)
NotificationFactory.register("push", PushNotification)
NotificationFactory.register("slack", SlackNotification)

# Usage — adding a new channel never touches this code
notification = NotificationFactory.create("email", to="user@example.com", body="Hello")
notification.send()
```

### Pattern 4: Strategy Pattern

```
USE WHEN: You have multiple algorithms/approaches for the same task.
BENEFIT: Swap algorithms at runtime without changing the client.
```

```javascript
// TypeScript example
interface PricingStrategy {
  calculatePrice(basePrice: number, quantity: number): number;
}

class RegularPricing implements PricingStrategy {
  calculatePrice(basePrice: number, quantity: number): number {
    return basePrice * quantity;
  }
}

class BulkPricing implements PricingStrategy {
  calculatePrice(basePrice: number, quantity: number): number {
    if (quantity >= 100) return basePrice * quantity * 0.7;
    if (quantity >= 50) return basePrice * quantity * 0.8;
    if (quantity >= 10) return basePrice * quantity * 0.9;
    return basePrice * quantity;
  }
}

class SubscriptionPricing implements PricingStrategy {
  calculatePrice(basePrice: number, quantity: number): number {
    return basePrice * quantity * 0.75; // 25% subscriber discount
  }
}

class PriceCalculator {
  constructor(private strategy: PricingStrategy) {}

  setStrategy(strategy: PricingStrategy) {
    this.strategy = strategy;
  }

  calculate(basePrice: number, quantity: number): number {
    return this.strategy.calculatePrice(basePrice, quantity);
  }
}
```

### Pattern 5: Observer / Event Pattern

```
USE WHEN: Multiple parts of the system need to react to something happening.
BENEFIT: Decoupled components, easy to add new reactions.
```

```python
# Event-driven approach
from dataclasses import dataclass
from typing import Callable

class EventBus:
    def __init__(self):
        self._handlers: dict[str, list[Callable]] = {}

    def subscribe(self, event_type: str, handler: Callable):
        self._handlers.setdefault(event_type, []).append(handler)

    def publish(self, event_type: str, data: dict):
        for handler in self._handlers.get(event_type, []):
            handler(data)

# Setup
event_bus = EventBus()

# Different parts of the system subscribe to events
event_bus.subscribe("order.created", send_confirmation_email)
event_bus.subscribe("order.created", update_inventory)
event_bus.subscribe("order.created", notify_warehouse)
event_bus.subscribe("order.created", update_analytics)

# Publishing an event triggers ALL subscribers — no coupling between them
event_bus.publish("order.created", {"order_id": "123", "items": [...]})

# Adding a new reaction (e.g., notify Slack) = one line, zero changes to existing code
event_bus.subscribe("order.created", notify_slack_channel)
```

---

## Pragmatic Principles

### DRY — Don't Repeat Yourself

```
RULE: Every piece of knowledge should have a single, authoritative source.

BUT: Don't over-DRY. If two pieces of code look similar but serve
different purposes and might evolve independently, duplication is fine.

THE RULE OF THREE:
- First time: just write it
- Second time: note the duplication, leave it
- Third time: refactor into a shared abstraction
```

```python
# BAD — repeated validation logic
def create_user(email):
    if not email or "@" not in email or len(email) > 255:
        raise ValueError("Invalid email")
    ...

def update_email(user_id, new_email):
    if not new_email or "@" not in new_email or len(new_email) > 255:
        raise ValueError("Invalid email")
    ...

# GOOD — single source of truth
def validate_email(email: str) -> str:
    """Validate and normalize an email address."""
    if not email or "@" not in email or len(email) > 255:
        raise ValueError(f"Invalid email: {email}")
    return email.lower().strip()

def create_user(email: str):
    email = validate_email(email)
    ...

def update_email(user_id: str, new_email: str):
    new_email = validate_email(new_email)
    ...
```

### KISS — Keep It Simple

```
RULE: The simplest solution that works IS the best solution.
Don't add abstraction layers "in case we need them later."

BEFORE adding complexity, ask:
1. Does this solve a problem we have RIGHT NOW?
2. Is the simpler version actually causing issues?
3. Would a new team member understand this in 5 minutes?
```

```python
# OVER-ENGINEERED for a simple use case
class UserNameFormatterFactory:
    def create_formatter(self, format_type):
        if format_type == "full":
            return FullNameFormatter()
        elif format_type == "first_only":
            return FirstNameFormatter()
        ...

# KISS — just a function
def format_user_name(user: User, include_last: bool = True) -> str:
    if include_last:
        return f"{user.first_name} {user.last_name}"
    return user.first_name
```

### YAGNI — You Aren't Gonna Need It

```
RULE: Don't build features or abstractions until you actually need them.

SIGNS YOU'RE VIOLATING YAGNI:
❌ "We might need this someday"
❌ "Let me add a plugin system just in case"
❌ "I'll make this configurable for future flexibility"
❌ Building an abstract base class when you only have one implementation

WHAT TO DO INSTEAD:
✅ Build what you need now
✅ Make it clean and well-tested
✅ Refactor when (IF) the new need actually arrives
```

---

## Anti-Patterns Claude Flags

### God Object / God Class

```
SYMPTOM: One class that knows or does everything.
FIX: Split by responsibility (SRP).

Claude flags any class with:
- More than 10 public methods
- More than 300 lines
- Dependencies on 5+ other modules
- Mixed responsibilities (DB + HTTP + business logic)
```

### Shotgun Surgery

```
SYMPTOM: One change requires editing many files across the codebase.
FIX: Consolidate related logic into a cohesive module.

Claude flags when:
- A single feature touches 5+ files
- The same type of change keeps hitting the same set of files
```

### Feature Envy

```
SYMPTOM: A method uses more data from another class than its own.
FIX: Move the method to the class whose data it uses.

Claude flags when a method:
- Calls getters on another object 3+ times
- Could logically belong to the other class
```

### Primitive Obsession

```
SYMPTOM: Using raw strings, ints, etc. instead of domain types.
FIX: Create value objects for domain concepts.
```

```python
# BAD — primitives everywhere
def create_order(user_email: str, product_id: str, quantity: int, price: float):
    # Is price in cents or dollars? Is quantity validated? Is email valid?
    ...

# GOOD — domain types carry their own validation
@dataclass(frozen=True)
class Email:
    value: str
    def __post_init__(self):
        if "@" not in self.value:
            raise ValueError(f"Invalid email: {self.value}")

@dataclass(frozen=True)
class Money:
    amount_cents: int
    currency: str = "USD"
    
    @property
    def dollars(self) -> float:
        return self.amount_cents / 100

@dataclass(frozen=True)
class Quantity:
    value: int
    def __post_init__(self):
        if self.value < 1:
            raise ValueError("Quantity must be positive")

def create_order(email: Email, product_id: ProductId, quantity: Quantity, price: Money):
    # Types enforce validity — no guessing
    ...
```

---

## How Claude Enforces This During Phase 2

While the developer is writing code, Claude:

1. **Checks class size** — flags classes exceeding 300 lines or 10+ public methods
2. **Checks coupling** — flags functions that depend on 5+ external modules
3. **Checks abstraction** — suggests interfaces when swappable implementations exist
4. **Checks duplication** — flags third occurrence of similar logic
5. **Flags anti-patterns** — God objects, feature envy, primitive obsession
6. **Suggests patterns** — recommends Repository, Service Layer, Strategy, etc. where they fit
7. **Guards against over-engineering** — flags abstractions with only one implementation

**Key principle:** Apply patterns where they solve real problems. Don't add complexity for theoretical future needs.
