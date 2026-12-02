from typing import Annotated

from fastapi import APIRouter, HTTPException, status, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy import select

import models
from database import get_db_session
from schemas import PostResponse, PostCreate, PostUpdate

router = APIRouter(prefix="/api/posts", tags=["posts"])

@router.post(
    "", response_model=PostResponse, status_code=status.HTTP_201_CREATED
)
async def create_post(post_create: PostCreate, db:Annotated[AsyncSession, Depends(get_db_session)]):
    get_user_stmt = select(models.User).where(models.User.id == post_create.user_id)
    get_user_result = await db.execute(get_user_stmt)
    user = get_user_result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    new_post = models.Post(
        title=post_create.title,
        content=post_create.content,
        user_id=post_create.user_id,
    )
    db.add(new_post)
    await db.commit()
    await db.refresh(new_post, attribute_names=["author"])
    return new_post

@router.get("", response_model=list[PostResponse])
async def get_posts(db: Annotated[AsyncSession, Depends(get_db_session)]):
    result = await db.execute(
        select(models.Post)
        .options(selectinload(models.Post.author))
    )
    posts = result.scalars().all()
    return posts

@router.get("/{post_id}", response_model=PostResponse)
async def get_post(post_id: int, db: Annotated[AsyncSession, Depends(get_db_session)]):
    post_stmt = (
        select(models.Post)
        .where(models.Post.id == post_id)
        .options(selectinload(models.Post.author))
    )
    post_result = await db.execute(post_stmt)
    post = post_result.scalar_one_or_none()
    if post:
        return post
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

@router.patch("/{post_id}", response_model=PostResponse)
async def update_post_partial(
    post_id: int,
    post_update_data: PostUpdate,
    db: Annotated[AsyncSession, Depends(get_db_session)]
):
    post_stmt = select(models.Post).where(models.Post.id == post_id)
    post_result = await db.execute(post_stmt)
    post = post_result.scalar_one_or_none()
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Post not found"
        )
    data_for_update = post_update_data.model_dump(exclude_unset=True)
    for field, value in data_for_update.items():
        setattr(post, field, value)

    await db.commit()
    await db.refresh(post, attribute_names=["author"])
    return post

@router.put("/{post_id}", response_model=PostResponse)
async def update_post_full(
    post_id: int,
    post_update_data: PostCreate,
    db: Annotated[AsyncSession, Depends(get_db_session)],
):
    post_stmt = select(models.Post).where(models.Post.id == post_id)
    post_result = await db.execute(post_stmt)
    post = post_result.scalar_one_or_none()
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )
    if post_update_data.user_id != post.user_id:
        user_result = await db.execute(select(models.User).where(models.User.id == post_update_data.user_id))
        user = user_result.scalar_one_or_none()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
            )
    post.title = post_update_data.title
    post.content = post_update_data.content
    post.user_id = post_update_data.user_id

    await db.commit()
    await db.refresh(post, attribute_names=["author"])
    return post


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(post_id: int, db: Annotated[AsyncSession, Depends(get_db_session)]):
    post_stmt = select(models.Post).where(models.Post.id == post_id)
    post_result = await db.execute(post_stmt)
    post = post_result.scalar_one_or_none()
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )
    await db.delete(post)
    await db.commit()