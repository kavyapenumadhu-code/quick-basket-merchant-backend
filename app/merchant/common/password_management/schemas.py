
from pydantic import BaseModel, Field


class ForgotPasswordRequest(BaseModel):
    identifier: str = Field(min_length=1)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=1)
    password: str = Field(min_length=8)


class ChangePasswordRequest(BaseModel):
    currentPassword: str = Field(min_length=1)
    newPassword: str = Field(min_length=8)


class RefreshTokenRequest(BaseModel):
    refreshToken: str = Field(min_length=1)
