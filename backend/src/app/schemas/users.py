from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class SimpleUserModel(BaseModel):
    uuid: str
    username: str
    bio: str | None = None
    appearance: str = "auto"
    is_public: bool = False


class PublicUserModel(BaseModel):
    uuid: str
    username: str
    bio: str | None = None
    is_public: bool = False


class MeModel(BaseModel):
    uuid: str
    username: str
    email: EmailStr
    first_name: str | None = None
    last_name: str | None = None
    is_verified: bool = False
    preferred_language: str = "es"
    auth_provider: str = "internal"
    bio: str | None = None
    appearance: str = "auto"
    is_public: bool = False
    atlas_onboarding_completed: bool = False
    is_superuser: bool = False
    has_password: bool = False
    is_active: bool = True
    created: str | None = None
    modified: str | None = None


class MeUpdateRequest(BaseModel):
    username: str | None = Field(default=None, max_length=150)
    first_name: str | None = Field(default=None, max_length=150)
    last_name: str | None = Field(default=None, max_length=150)
    preferred_language: Literal["es", "en"] | None = None
    bio: str | None = Field(default=None, max_length=1000)
    appearance: Literal["auto", "light", "dark"] | None = None
    is_public: bool | None = None
    atlas_onboarding_completed: bool | None = None


class PasswordChangeRequest(BaseModel):
    current_password: str | None = Field(default=None, max_length=1024)
    new_password: str = Field(min_length=1, max_length=1024)


class SessionTokensModel(BaseModel):
    access: str
    refresh: str


class AccountDeleteRequest(BaseModel):
    password: str | None = Field(default=None, max_length=1024)
    confirm: str = Field(max_length=150)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=1024)
    username: str | None = Field(default=None, max_length=150)


class GoogleLoginRequest(BaseModel):
    token: str


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    new_password: str = Field(max_length=1024)


class TokenRefreshRequest(BaseModel):
    refresh: str


class TokenVerifyRequest(BaseModel):
    token: str


class TokenPairModel(BaseModel):
    access: str
    refresh: str
    user: MeModel
