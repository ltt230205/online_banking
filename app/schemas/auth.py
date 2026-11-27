from datetime import date

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def password_strength(value: str) -> str:
    """Shared password policy: 8-128 characters, upper and lower case letters and a digit."""
    if not any(char.isupper() for char in value) or not any(char.islower() for char in value):
        raise ValueError("Password must contain uppercase and lowercase letters")
    if not any(char.isdigit() for char in value):
        raise ValueError("Password must contain a digit")
    return value


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=128)
    email: EmailStr
    phone: str = Field(min_length=9, max_length=20)
    full_name: str = Field(min_length=2, max_length=150)
    date_of_birth: date
    identity_number: str = Field(min_length=6, max_length=30)
    address: str | None = Field(default=None, max_length=1000)

    @field_validator("password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return password_strength(value)


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    """access_token is null when the user has 2FA on: call POST /auth/login/2fa with challenge_id + OTP."""

    access_token: str | None
    token_type: str = "bearer"
    two_factor_required: bool = False
    challenge_id: int | None = None
    development_otp: str | None = None


class TwoFactorLoginRequest(BaseModel):
    challenge_id: int
    otp: str = Field(pattern=r"^[0-9]{6}$")


class ForgotPasswordRequest(BaseModel):
    # Plain string, not EmailStr: seed accounts use the reserved .local domain.
    email: str = Field(min_length=3, max_length=255, pattern=r"^[^@\s]+@[^@\s]+$")


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return password_strength(value)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return password_strength(value)


class TwoFactorUpdateRequest(BaseModel):
    enabled: bool
    password: str = Field(min_length=1, max_length=128)


class TwoFactorStatus(BaseModel):
    two_factor_enabled: bool


class MessageResponse(BaseModel):
    message: str


class RegisterResponse(BaseModel):
    user_id: int
    customer_id: int
    username: str
    kyc_status: str


class EmployeeCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=128)
    email: EmailStr


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    # Legacy seed rows use @bank.local; keep the JSON string contract for reads.
    email: str = Field(json_schema_extra={"format": "email"})
    status: str
    created_at: datetime


class SessionUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    status: str
    role_name: str
