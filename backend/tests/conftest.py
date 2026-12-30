import os
import shutil
import tempfile
import pytest

# Configure isolated, keyless, offline-safe test environment BEFORE importing app modules.
_TEST_TMPDIR = tempfile.mkdtemp(prefix="arogya_setu_pytest_")
_TEST_DB_PATH = os.path.join(_TEST_TMPDIR, "test_arogya.db").replace("\\", "/")

os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH}"
os.environ["GROQ_API_KEY"] = ""
os.environ["QDRANT_URL"] = ""
os.environ["QDRANT_API_KEY"] = ""
os.environ["REDIS_URL"] = ""
os.environ["CLOUDINARY_CLOUD_NAME"] = ""
os.environ["CLOUDINARY_API_KEY"] = ""
os.environ["CLOUDINARY_API_SECRET"] = ""
os.environ["VOICE_ENABLE_INDIC_AI"] = "false"
os.environ["SECRET_KEY"] = "test-secret-key-ci-only-not-for-production"

from fastapi.testclient import TestClient  # noqa: E402
from app.config.settings import get_settings  # noqa: E402

get_settings.cache_clear()

from app.main import app  # noqa: E402
from app.config.db import SessionLocal  # noqa: E402
from app.services.voice_service import IndicTTSService  # noqa: E402


async def _fake_synthesize(*args, **kwargs):
    return {
        "audio_bytes": b"ID3TEST",
        "content_type": "audio/mpeg",
        "engine": "mock_offline_tts",
    }


async def _fake_warmup(*args, **kwargs):
    return None


@pytest.fixture(scope="session")
def client():
    orig_synth = IndicTTSService.synthesize
    orig_warmup = IndicTTSService.warmup_indian_greetings
    IndicTTSService.synthesize = staticmethod(_fake_synthesize)
    IndicTTSService.warmup_indian_greetings = staticmethod(_fake_warmup)
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        IndicTTSService.synthesize = orig_synth
        IndicTTSService.warmup_indian_greetings = orig_warmup


@pytest.fixture()
def db_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(_TEST_TMPDIR, ignore_errors=True)
