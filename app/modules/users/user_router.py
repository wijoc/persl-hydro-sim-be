import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.database import get_db
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import UserCreate, UserUpdate, UserResponse
from app.modules.users.service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


def _get_service(db: Annotated[AsyncSession, Depends(get_db)]) -> UserService:
    return UserService(repository=UserRepository(db))


@router.get("/", response_model=list[UserResponse])
async def list_users(
    service: Annotated[UserService, Depends(_get_service)],
):
    return await service.get_all_users()


# @router.get("/{user_id}", response_model=UserResponse)
# async def get_user(
#     user_id: uuid.UUID,
#     service: Annotated[UserService, Depends(_get_service)],
# ):
#     return await service.get_user_by_id(user_id)


# @router.post("/", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
# async def create_user(
#     payload: UserCreate,
#     service: Annotated[UserService, Depends(_get_service)],
# ):
#     return await service.create_user(payload)


# @router.patch("/{user_id}", response_model=UserResponse)
# async def update_user(
#     user_id: uuid.UUID,
#     payload: UserUpdate,
#     service: Annotated[UserService, Depends(_get_service)],
# ):
#     return await service.update_user(user_id, payload)


# @router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
# async def delete_user(
#     user_id: uuid.UUID,
#     service: Annotated[UserService, Depends(_get_service)],
# ):
#     await service.delete_user(user_id)
