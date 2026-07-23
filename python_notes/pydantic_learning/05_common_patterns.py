"""
Common Pydantic Patterns - Quick Reference

This file contains ready-to-use patterns for common Pydantic scenarios.
Copy and adapt these for your own projects!
"""

from pydantic import BaseModel, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional, List, Dict, Literal, Any
from datetime import datetime, date
from decimal import Decimal
import re


# ============================================================================
# PATTERN 1: Basic Model with Validation
# ============================================================================

class User(BaseModel):
    """Basic user model with field constraints."""
    id: int = Field(gt=0)
    username: str = Field(min_length=3, max_length=50)
    email: str
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.now)

    @field_validator('email')
    @classmethod
    def validate_email(cls, v: str) -> str:
        if '@' not in v:
            raise ValueError('Invalid email')
        return v.lower()


# ============================================================================
# PATTERN 2: Settings from Environment Variables
# ============================================================================

class AppSettings(BaseSettings):
    """Application settings loaded from environment variables."""
    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        case_sensitive=False,
        extra='ignore'
    )

    # Application
    app_name: str = 'MyApp'
    debug: bool = False

    # Database
    database_url: str
    database_pool_size: int = 10

    # API
    api_key: str
    api_timeout: int = 30

    # Features
    feature_flags: List[str] = Field(default_factory=list)


# ============================================================================
# PATTERN 3: Nested Configuration with Prefixes
# ============================================================================

class DatabaseConfig(BaseModel):
    host: str
    port: int
    username: str
    password: str
    database: str

class RedisConfig(BaseModel):
    host: str
    port: int
    db: int = 0

class NestedSettings(BaseSettings):
    """Nested settings using env var prefixes."""
    model_config = SettingsConfigDict(
        env_prefix='APP_',
        env_nested_delimiter='__'
    )
    # Set via APP__DATABASE__HOST, APP__DATABASE__PORT, etc.
    database: DatabaseConfig
    # Set via APP__REDIS__HOST, APP__REDIS__PORT, etc.
    redis: RedisConfig


# ============================================================================
# PATTERN 4: API Response Model
# ============================================================================

class PaginationMeta(BaseModel):
    total: int
    page: int
    per_page: int
    total_pages: int

class APIResponse(BaseModel):
    """Generic API response wrapper."""
    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    meta: Optional[PaginationMeta] = None
    timestamp: datetime = Field(default_factory=datetime.now)


# ============================================================================
# PATTERN 5: Data Transfer Object (DTO)
# ============================================================================

class CreateUserDTO(BaseModel):
    """Data transfer object for creating a user."""
    username: str = Field(min_length=3, max_length=50)
    email: str
    password: str = Field(min_length=8)

    @field_validator('password')
    @classmethod
    def validate_password(cls, v: str) -> str:
        if not re.search(r'[A-Z]', v):
            raise ValueError('Password must contain uppercase')
        if not re.search(r'\d', v):
            raise ValueError('Password must contain digit')
        return v

class UserResponseDTO(BaseModel):
    """DTO for user responses (excludes password)."""
    id: int
    username: str
    email: str
    is_active: bool
    created_at: datetime

    model_config = {'from_attributes': True}  # For ORM models


# ============================================================================
# PATTERN 6: Immutable Model
# ============================================================================

class ImmutableConfig(BaseModel):
    """Config that can't be modified after creation."""
    model_config = {'frozen': True}

    api_key: str
    environment: Literal['dev', 'staging', 'prod']
    max_retries: int = 3

# config = ImmutableConfig(api_key='secret', environment='prod')
# config.api_key = 'new'  # Raises ValidationError!


# ============================================================================
# PATTERN 7: Model with Computed Fields
# ============================================================================

class Product(BaseModel):
    """Product with computed properties."""
    name: str
    price: Decimal
    tax_rate: Decimal = Decimal('0.08')

    @property
    def price_with_tax(self) -> Decimal:
        return self.price * (1 + self.tax_rate)

    @property
    def formatted_price(self) -> str:
        return f"${self.price_with_tax:.2f}"


# ============================================================================
# PATTERN 8: Cross-Field Validation
# ============================================================================

class DateRange(BaseModel):
    """Date range with cross-field validation."""
    start_date: date
    end_date: date

    @model_validator(mode='after')
    def validate_date_order(self) -> 'DateRange':
        if self.end_date < self.start_date:
            raise ValueError('end_date must be after start_date')
        return self

    @property
    def duration_days(self) -> int:
        return (self.end_date - self.start_date).days


# ============================================================================
# PATTERN 9: Conditional Validation
# ============================================================================

class PaymentMethod(BaseModel):
    """Payment with conditional validation."""
    method: Literal['credit_card', 'bank_transfer', 'paypal']

    # Only required for credit card
    card_number: Optional[str] = None
    card_expiry: Optional[str] = None

    # Only required for bank transfer
    account_number: Optional[str] = None
    routing_number: Optional[str] = None

    # Only required for PayPal
    paypal_email: Optional[str] = None

    @model_validator(mode='after')
    def validate_payment_details(self) -> 'PaymentMethod':
        if self.method == 'credit_card':
            if not self.card_number or not self.card_expiry:
                raise ValueError('Credit card requires card_number and card_expiry')
        elif self.method == 'bank_transfer':
            if not self.account_number or not self.routing_number:
                raise ValueError('Bank transfer requires account and routing numbers')
        elif self.method == 'paypal':
            if not self.paypal_email:
                raise ValueError('PayPal requires paypal_email')
        return self


# ============================================================================
# PATTERN 10: LLM Response Structure
# ============================================================================

class LLMSentiment(BaseModel):
    """Structured LLM output for sentiment analysis."""
    sentiment: Literal['positive', 'negative', 'neutral']
    confidence: float = Field(ge=0, le=1)
    explanation: str
    keywords: List[str] = Field(default_factory=list)

class LLMExtraction(BaseModel):
    """Generic structure for LLM data extraction."""
    entities: List[str] = Field(description="Named entities found")
    summary: str = Field(description="Brief summary")
    category: str = Field(description="Content category")
    metadata: Dict[str, Any] = Field(default_factory=dict)


# ============================================================================
# PATTERN 11: Validation with Custom Error Messages
# ============================================================================

class StrictUser(BaseModel):
    """User with detailed validation messages."""
    username: str
    age: int

    @field_validator('username')
    @classmethod
    def validate_username(cls, v: str) -> str:
        if len(v) < 3:
            raise ValueError(
                'Username too short. Must be at least 3 characters. '
                f'You provided: {len(v)} characters.'
            )
        if not v.isalnum():
            raise ValueError(
                'Username must be alphanumeric. '
                f'Invalid characters found in: {v}'
            )
        return v

    @field_validator('age')
    @classmethod
    def validate_age(cls, v: int) -> int:
        if v < 0:
            raise ValueError(f'Age cannot be negative. You provided: {v}')
        if v > 150:
            raise ValueError(f'Age seems unrealistic. You provided: {v}')
        return v


# ============================================================================
# PATTERN 12: Data Sanitization
# ============================================================================

class SanitizedInput(BaseModel):
    """Sanitize user input to prevent XSS, etc."""
    username: str
    bio: Optional[str] = None

    @field_validator('username', 'bio')
    @classmethod
    def sanitize(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        # Strip whitespace
        v = v.strip()
        # Remove null bytes
        v = v.replace('\x00', '')
        # Limit length
        return v[:500]


# ============================================================================
# PATTERN 13: Aliasing Field Names
# ============================================================================

class APIModel(BaseModel):
    """Map API fields to Python-friendly names."""
    model_config = {'populate_by_name': True}

    user_id: int = Field(alias='userId')
    first_name: str = Field(alias='firstName')
    last_name: str = Field(alias='lastName')
    is_active: bool = Field(alias='isActive')

# Can parse both: {"userId": 1, ...} and {"user_id": 1, ...}


# ============================================================================
# PATTERN 14: Partial Updates
# ============================================================================

class UserUpdate(BaseModel):
    """Model for partial user updates - all fields optional."""
    username: Optional[str] = None
    email: Optional[str] = None
    is_active: Optional[bool] = None

    @model_validator(mode='after')
    def check_at_least_one_field(self) -> 'UserUpdate':
        if not any([self.username, self.email, self.is_active is not None]):
            raise ValueError('At least one field must be provided for update')
        return self


# ============================================================================
# PATTERN 15: Reusable Validators
# ============================================================================

def validate_positive(v: int | float) -> int | float:
    """Reusable validator for positive numbers."""
    if v <= 0:
        raise ValueError('Must be positive')
    return v

def validate_non_empty_string(v: str) -> str:
    """Reusable validator for non-empty strings."""
    if not v.strip():
        raise ValueError('String cannot be empty')
    return v.strip()

class ProductWithReusableValidators(BaseModel):
    name: str
    price: float
    quantity: int

    _validate_name = field_validator('name')(validate_non_empty_string)
    _validate_price = field_validator('price')(validate_positive)
    _validate_quantity = field_validator('quantity')(validate_positive)


# ============================================================================
# PATTERN 16: Error Handling Wrapper
# ============================================================================

from pydantic import ValidationError
from typing import Union

class ValidationResult(BaseModel):
    """Wrapper for validation results."""
    success: bool
    data: Optional[Any] = None
    errors: List[str] = Field(default_factory=list)

def safe_validate(model_class: type[BaseModel], data: dict) -> ValidationResult:
    """Safely validate data and return structured result."""
    try:
        instance = model_class.model_validate(data)
        return ValidationResult(success=True, data=instance)
    except ValidationError as e:
        errors = [f"{err['loc'][0]}: {err['msg']}" for err in e.errors()]
        return ValidationResult(success=False, errors=errors)


# ============================================================================
# Usage Examples
# ============================================================================

if __name__ == '__main__':
    # Example 1: Basic user
    user = User(
        id=1,
        username='johndoe',
        email='John@Example.COM'
    )
    print(f"User: {user.username}, {user.email}")

    # Example 2: Settings from environment
    # Requires environment variables or .env file
    # settings = AppSettings()

    # Example 3: Product with computed field
    product = Product(name='Laptop', price=Decimal('999.99'))
    print(f"Product: {product.formatted_price}")

    # Example 4: Date range validation
    date_range = DateRange(
        start_date=date(2024, 1, 1),
        end_date=date(2024, 12, 31)
    )
    print(f"Duration: {date_range.duration_days} days")

    # Example 5: Safe validation
    result = safe_validate(User, {
        'id': 1,
        'username': 'ab',  # Too short
        'email': 'test@example.com'
    })
    if not result.success:
        print(f"Validation errors: {result.errors}")

    print("\n✓ All patterns demonstrated!")
