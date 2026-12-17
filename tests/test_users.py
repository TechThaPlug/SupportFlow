
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User  # noqa: F401

test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(
    bind=test_engine,
    autoflush=False,
    autocommit=False,
)


@pytest.fixture
def client():
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


def register_test_user(client):
    return client.post(
        "/api/v1/users/register",
        json={
            "email": "newuser@example.com",
            "full_name": "New User",
            "password": "StrongTestPassword123!",
        },
    )


def login_test_user(client):
    return client.post(
        "/api/v1/users/login",
        json={
            "email": "newuser@example.com",
            "password": "StrongTestPassword123!",
        },
    )


def test_register_user_successfully(client):
    response = register_test_user(client)

    assert response.status_code == 201

    data = response.json()
    assert data["email"] == "newuser@example.com"
    assert data["full_name"] == "New User"
    assert data["role"] == "customer"
    assert data["is_active"] is True
    assert "password" not in data
    assert "hashed_password" not in data


def test_register_duplicate_email_returns_conflict(client):
    first_response = register_test_user(client)
    second_response = register_test_user(client)

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_register_invalid_email_returns_validation_error(client):
    response = client.post(
        "/api/v1/users/register",
        json={
            "email": "not-an-email",
            "full_name": "Invalid User",
            "password": "StrongTestPassword123!",
        },
    )

    assert response.status_code == 422


def test_register_short_password_returns_validation_error(client):
    response = client.post(
        "/api/v1/users/register",
        json={
            "email": "shortpassword@example.com",
            "full_name": "Short Password",
            "password": "short",
        },
    )

    assert response.status_code == 422


def test_login_returns_access_token(client):
    register_test_user(client)

    response = login_test_user(client)

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert "access_token" in response.json()


def test_login_rejects_incorrect_password(client):
    register_test_user(client)

    response = client.post(
        "/api/v1/users/login",
        json={
            "email": "newuser@example.com",
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password."


def test_profile_requires_authentication(client):
    response = client.get("/api/v1/users/me")

    assert response.status_code == 401


def test_authenticated_user_can_access_profile(client):
    register_test_user(client)
    login_response = login_test_user(client)

    token = login_response.json()["access_token"]

    response = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == "newuser@example.com"
    assert response.json()["full_name"] == "New User"


def test_profile_rejects_invalid_token(client):
    response = client.get(
        "/api/v1/users/me",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401
def test_inactive_user_cannot_access_profile(client):
    register_test_user(client)
    login_response = login_test_user(client)

    token = login_response.json()["access_token"]

    from app.models.user import User

    db = TestingSessionLocal()
    try:
        user = db.query(User).filter_by(
            email="newuser@example.com"
        ).first()
        user.is_active = False
        db.commit()
    finally:
        db.close()

    response = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401