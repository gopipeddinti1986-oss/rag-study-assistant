from pydantic import BaseModel, EmailStr, Field, field_validator


class ProfileUpdate(BaseModel):
    name: str = Field(min_length=3, max_length=50)

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, value):
        return value.strip() if isinstance(value, str) else value


class NewPassword(BaseModel):
    password: str = Field(min_length=15, max_length=128, repr=False)

    @field_validator("password")
    @classmethod
    def strong_password(cls, value):
        normalized = value.strip().casefold()
        if (len(normalized) < 15 or len(set(normalized)) < 6
                or normalized in {"password123456789", "123456789012345", "qwertyuiopasdfgh",
                                  "thisisapassword", "passwordpassword"}):
            raise ValueError("Choose a less predictable passphrase")
        return value


class UserCreate(NewPassword, ProfileUpdate):
    email: EmailStr


class RecoveryRequest(BaseModel):
    email: EmailStr


class PasswordReset(NewPassword):
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$", repr=False)
