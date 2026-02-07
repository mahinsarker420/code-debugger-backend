from pydantic import BaseModel,EmailStr,field_validator
from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional, List


class UserCreate(BaseModel):
    first_name: str
    last_name: str
    username: str
    email: EmailStr
    password: str



class UserLogin(BaseModel):
    email: Optional[EmailStr] = None
    username: Optional[str] = None
    password: str

    # This validator ensures at least one of email or username is provided
    @field_validator("email", "username", mode="before")
    def email_or_username_required(cls, v, info):
        # info.data contains all fields in this model
        if not (v or info.data.get("email") or info.data.get("username")):
            raise ValueError("Either email or username must be provided")
        return v


class UserResponse(BaseModel):
    id: str
    first_name: str
    last_name: str
    username: str
    email: EmailStr
    is_active: bool
    is_verified: bool

    class Config:
        orm_mode = True


class ForgetPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    password: str
    confirm_password: str

    @field_validator("confirm_password")
    def passwords_match(cls, v, info):
        if "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match")
        return v

# Request schema for password change
class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str
    confirm_new_password: Optional[str] = None
    
    @field_validator("confirm_new_password", mode="before")
    def passwords_match(cls, v, info):
        if v and "new_password" in info.data and v != info.data["new_password"]:
            raise ValueError("Passwords do not match")
        return v


class UpdateProfileRequest(BaseModel):
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None

    @field_validator("username")
    def validate_username(cls, v):
        if v is not None:
            if len(v) < 3:
                raise ValueError("Username must be at least 3 characters")
            if len(v) > 30:
                raise ValueError("Username must be less than 30 characters")
            if not all(c.isalnum() or c in "_-" for c in v):
                raise ValueError("Username can only contain letters, numbers, underscores, and hyphens")
        return v

    
class EmailSchema(BaseModel):
    email: List[EmailStr]