import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

# Parse the database URL and ensure parent folder exists if SQLite is used
db_url = settings.DATABASE_URL

# Fallback to /tmp on Vercel / Serverless read-only environments
if os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
    if "fraudtrace.db" in db_url or db_url.startswith("sqlite:///./") or db_url == "sqlite:///data/fraudtrace.db":
        db_url = "sqlite:////tmp/fraudtrace.db"

if db_url.startswith("sqlite:///"):
    relative_path = db_url.replace("sqlite:///", "")
    # Check if relative_path is a file path
    parent_dir = os.path.dirname(relative_path)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)

# Connect arguments for SQLite to allow multiple threads
connect_args = {}
if db_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(db_url, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    import app.models  # noqa: F401
    from sqlalchemy import text

    Base.metadata.create_all(bind=engine)

    # Lightweight SQLite schema upgrade for existing local DBs adding workspace_id
    if db_url.startswith("sqlite"):
        try:
            with engine.begin() as conn:
                cols = [row[1] for row in conn.execute(text("PRAGMA table_info(conversations)"))]
                if "workspace_id" not in cols:
                    conn.execute(text("ALTER TABLE conversations ADD COLUMN workspace_id VARCHAR"))
                    conn.execute(
                        text("CREATE INDEX IF NOT EXISTS ix_conversations_workspace_id ON conversations(workspace_id)")
                    )
        except Exception:
            pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
