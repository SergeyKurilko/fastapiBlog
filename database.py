from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

DB_URL = "sqlite+aiosqlite:///./fastapi_blog.db"

engine = create_async_engine(url=DB_URL, connect_args={"check_same_thread": False}, echo=True)

SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

class Base(DeclarativeBase):
    pass

async def get_db_session():
    async with SessionLocal() as db_session:
        yield db_session


