from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator, EmailStr, ConfigDict
from typing import Optional, Annotated


class UserCreate(BaseModel):
    username: str
    email:EmailStr
    password: str
    repeat_password: str

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str):
        if len(value) < 8:
            raise ValueError(f"Password must be at least 8 characters long")

        return value

    @model_validator(mode="after")
    def check_passwords_match(self) -> "UserCreate":
        if self.password != self.repeat_password:
            raise ValueError("Passwords do not match")
        return self


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr
    created_at: datetime


class UserUpdate(BaseModel):
    username: Optional[Annotated[str, Field(max_length=50)]] = None
    email: Optional[EmailStr] = None
    password: Optional[Annotated[str, Field(min_length=8)]] = None


if __name__ == "__main__":
    u = UserCreate(
        username="testuser",
        email="testuser@example.com",
        password="12345678",
        repeat_password="12345678"
    )

    print(u)
    print(u.model_dump())