import uuid

from fastapi import HTTPException, status

from app.models.user import User
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import UserCreate, UserUpdate


class UserService:
    def __init__(self, repository: UserRepository) -> None:
        self.repository = repository

    async def get_all_users(self) -> list[User]:
        return await self.repository.get_all()

    async def get_user_by_id(self, user_id: uuid.UUID) -> User:
        user = await self.repository.get_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with id '{user_id}' not found",
            )
        return user

    async def create_user(self, payload: UserCreate) -> User:
        return await self.repository.create(payload)

    async def update_user(self, user_id: uuid.UUID, payload: UserUpdate) -> User:
        user = await self.get_user_by_id(user_id)
        return await self.repository.update(user, payload)

    async def delete_user(self, user_id: uuid.UUID) -> None:
        user = await self.get_user_by_id(user_id)
        await self.repository.delete(user)
