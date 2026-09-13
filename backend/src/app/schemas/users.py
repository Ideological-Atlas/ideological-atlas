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


class MeUpdateRequest(BaseModel):
    username: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    preferred_language: str | None = None
    bio: str | None = None
    appearance: str | None = None
    is_public: bool | None = None
    atlas_onboarding_completed: bool | None = None


class UserSetPasswordRequest(BaseModel):
    password: str = Field(min_length=1)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    username: str | None = None


class GoogleLoginRequest(BaseModel):
    token: str


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    new_password: str


class TokenRefreshRequest(BaseModel):
    refresh: str


class TokenVerifyRequest(BaseModel):
    token: str


class TokenPairModel(BaseModel):
    access: str
    refresh: str
    user: MeModel
