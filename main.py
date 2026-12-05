from typing import Annotated
from contextlib import asynccontextmanager

from starlette.exceptions import HTTPException as StarletteHttpException
from fastapi import FastAPI, Request, HTTPException, status, Depends
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from fastapi.exceptions import RequestValidationError
from sqlalchemy import select

import models
from database import Base, engine, get_db_session
from routers.posts import router as post_router
from routers.users import router as user_router

# Создание БД
@asynccontextmanager
async def lifespan(_app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()

templates = Jinja2Templates(directory="templates")

app = FastAPI(lifespan=lifespan)
app.include_router(post_router)
app.include_router(user_router)

app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/media", StaticFiles(directory="media"), name="media")


@app.get("/", include_in_schema=False, name="home")
@app.get("/posts", include_in_schema=False, name="posts")
async def home_page(request: Request, db: Annotated[AsyncSession, Depends(get_db_session)]):
    result = await db.execute(
        select(models.Post)
        .options(selectinload(models.Post.author))
        .order_by(models.Post.created_at.desc())
    )
    posts = result.scalars().all()
    return templates.TemplateResponse(
        request,
        "home_page.html",
        context={"posts": posts, "title": "Посты"}
    )

@app.get("/posts/{post_id}", include_in_schema=False)
async def get_post_detail_page(request: Request, post_id: int, db: Annotated[AsyncSession, Depends(get_db_session)]):
    result = await db.execute(
        select(models.Post)
        .where(models.Post.id == post_id)
        .options(selectinload(models.Post.author))
    )
    post = result.scalars().first()
    if post:
        context = {"title": post.title[:20], "post": post}
        return templates.TemplateResponse(
            request,
            "post_detail.html",
            context=context
        )
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")


@app.get("/users/{user_id}/posts", include_in_schema=False, name="posts_by_user")
async def user_posts_page(
        request: Request,
        user_id: int,
        db: Annotated[AsyncSession, Depends(get_db_session)]
):
    get_user_stmt = select(models.User).where(models.User.id == user_id)
    get_user_result = await db.execute(get_user_stmt)
    user = get_user_result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )
    posts_stmt = (
        select(models.Post)
        .where(models.Post.user_id == user.id)
        .options(selectinload(models.Post.author))
        .order_by(models.Post.created_at.desc())
    )
    posts_result = await db.execute(posts_stmt)
    posts = posts_result.scalars().all()
    return templates.TemplateResponse(
        request,
        "user_posts.html",
        {"posts": posts, "title": f"Посты от {user.username}", "user": user}
    )

@app.exception_handler(StarletteHttpException)
async def general_http_exception_handler(request: Request, exception: StarletteHttpException):
    if request.url.path.startswith("/api"):
        return await http_exception_handler(request, exception)
    message = exception.detail if exception.detail else "Что-то пошло не так. Повторите запрос."
    return templates.TemplateResponse(
        request,
        "error.html",
        context={
            "error_message": message,
            "status_code": exception.status_code
        },
        status_code=exception.status_code
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exception: RequestValidationError):
    if request.url.path.startswith("/api"):
        return await request_validation_exception_handler(request, exception)
    return templates.TemplateResponse(
        request,
        "error.html",
        context={
            "error_message": "Что-то пошло не так. Повторите запрос.",
            "status_code": status.HTTP_422_UNPROCESSABLE_CONTENT
        },
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT
    )
