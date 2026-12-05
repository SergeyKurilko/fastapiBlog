from typing import Annotated

from fastapi import APIRouter, HTTPException, status, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy import select

import models
from database import get_db_session
from schemas import PostResponse, UserCreate, UserResponse, UserUpdate

router = APIRouter(prefix="/api/users", tags=["users"])

@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(user: UserCreate, db: Annotated[AsyncSession, Depends(get_db_session)]):
    username_exist_stmt = select(models.User).where(models.User.username == user.username)
    username_exists_result = await db.execute(username_exist_stmt)
    existing_user = username_exists_result.scalar_one_or_none()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User already exists"
        )

    email_exists_stmt = select(models.User).where(models.User.email == user.email)
    email_exists_result = await db.execute(email_exists_stmt)
    email_exists_user = email_exists_result.scalar_one_or_none()
    if email_exists_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already exists"
        )
    new_user = models.User(
        username=user.username,
        email=user.email
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return new_user

@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: int, db: Annotated[AsyncSession, Depends(get_db_session)]):
    get_user_stmt = select(models.User).where(models.User.id == user_id)
    get_user_result = await db.execute(get_user_stmt)
    user = get_user_result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return user

@router.get("/{user_id}/posts", response_model=list[PostResponse], status_code=status.HTTP_200_OK)
async def get_posts_by_user(user_id: int, db: Annotated[AsyncSession, Depends(get_db_session)]):
    get_user_stmt = select(models.User).where(models.User.id == user_id)
    get_user_result = await db.execute(get_user_stmt)
    user = get_user_result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    posts_stmt = (
        select(models.Post)
        .where(models.Post.user_id == user.id)
        .options(selectinload(models.Post.author))
        .order_by(models.Post.created_at.desc())
    )
    posts_result = await db.execute(posts_stmt)
    posts = posts_result.scalars().all()
    return posts


@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    user_update_data: UserUpdate,
    db: Annotated[AsyncSession, Depends(get_db_session)]
):
    user_result = await db.execute(select(models.User).where(models.User.id == user_id))
    user = user_result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )
    user_result = await db.execute(select(models.User).where(models.User.username == user_update_data.username))
    user_with_name = user_result.scalar_one_or_none()
    if user_with_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already exists"
        )
    user_result = await db.execute(select(models.User).where(models.User.email == user_update_data.email))
    user_with_email = user_result.scalar_one_or_none()
    if user_with_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already exists"
        )
    if user_update_data.username:
        user.username = user_update_data.username
    if user_update_data.email:
        user.email = user_update_data.email
    if user_update_data.image:
        user.image = user_update_data.image
    await db.commit()
    await db.refresh(user)
    return user

@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(user_id: int, db: Annotated[AsyncSession, Depends(get_db_session)]):
    user_result = await db.execute(select(models.User).where(models.User.id == user_id))
    user = user_result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    await db.delete(user)
    await db.commit()