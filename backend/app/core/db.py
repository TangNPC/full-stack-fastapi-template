from sqlmodel import Session, create_engine, select

from app.core.config import settings

engine = create_engine(
    str(settings.DATABASE_URL),
    pool_pre_ping=True,
    pool_size=20,
    max_overflow=40,
)


def get_session():
    with Session(engine) as session:
        yield session
