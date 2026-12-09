from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.modules.user.model import UserRole


class EmailChangeRequest(BaseModel):
    new_email: EmailStr

class UserCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            'examples': [
                {
                    'username': 'joao.silva',
                    'email': 'joao.silva@empresa.com',
                    'password': 'troque-esta-senha',
                    'role': UserRole.USER.value,
                }
            ]
        }
    )

    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.USER


class UserUpdate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            'examples': [
                {
                    'username': 'joao.silva',
                    'password': 'troque-esta-senha',
                }
            ]
        }, extra='forbid'
    )

    username: str | None = Field(default=None, min_length=3, max_length=50)
    password: str | None = Field(default=None, min_length=8, max_length=128)


class AdminUserUpdate(UserUpdate):
    model_config = ConfigDict(
        json_schema_extra={
            'examples': [
                {
                    'username': 'joao.silva',
                    'password': 'troque-esta-senha',
                    'role': UserRole.USER.value,
                    'is_active': True,
                }
            ]
        }
    )

    role: UserRole | None = None
    is_active: bool | None = None


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    username: str
    email: EmailStr
    role: UserRole
    is_active: bool
