import os
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config.settings import settings
from app.db.models import Base

TEST_DATABASE_URL = "sqlite:///./test_supermarket.db"

@pytest.fixture(scope="function", autouse=True)
def configure_test_settings():
    orig_provider = settings.LLM_PROVIDER
    orig_key = settings.LLM_API_KEY
    settings.LLM_PROVIDER = "mock"
    settings.LLM_API_KEY = "MOCK_LLM_KEY"
    yield
    settings.LLM_PROVIDER = orig_provider
    settings.LLM_API_KEY = orig_key

@pytest.fixture(scope="function")
def db_session():
    engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        if os.path.exists("./test_supermarket.db"):
            try:
                os.remove("./test_supermarket.db")
            except Exception:
                pass
