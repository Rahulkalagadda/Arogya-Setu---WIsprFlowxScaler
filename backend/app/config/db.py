import os
from sqlalchemy import create_engine, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from .settings import get_settings

settings = get_settings()

# Determine primary DB URL
SQLALCHEMY_DATABASE_URL = settings.get_sqlalchemy_url()
IS_SQLITE = SQLALCHEMY_DATABASE_URL.startswith("sqlite")

def _create_resilient_engine():
    global SQLALCHEMY_DATABASE_URL, IS_SQLITE

    if not IS_SQLITE:
        try:
            connect_args = {}
            if "postgres" in SQLALCHEMY_DATABASE_URL:
                connect_args["connect_timeout"] = 3

            test_engine = create_engine(
                SQLALCHEMY_DATABASE_URL,
                pool_size=10,
                max_overflow=20,
                pool_recycle=3600,
                pool_pre_ping=True,
                connect_args=connect_args,
            )
            with test_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            print(f"[DB] Connected to primary database successfully.")
            return test_engine
        except Exception as e:
            if settings.is_production:
                raise RuntimeError(f"Primary production database connection failed: {e}") from e
            print(f"⚠️ Primary DB unreachable ({e}). Switching to resilient local SQLite database.")

    if SQLALCHEMY_DATABASE_URL.startswith("sqlite:///"):
        db_file = SQLALCHEMY_DATABASE_URL.replace("sqlite:///", "", 1)
        db_dir = os.path.dirname(db_file)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        return create_engine(
            SQLALCHEMY_DATABASE_URL,
            connect_args={"check_same_thread": False},
        )

    # Local SQLite fallback stored inside backend/
    backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sqlite_path = os.path.join(backend_dir, "sevasetu_local.db")
    SQLALCHEMY_DATABASE_URL = f"sqlite:///{sqlite_path}"
    IS_SQLITE = True
    print(f"[DB] Active local SQLite store: {sqlite_path}")
    return create_engine(
        SQLALCHEMY_DATABASE_URL,
        connect_args={"check_same_thread": False},
    )

engine = _create_resilient_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
