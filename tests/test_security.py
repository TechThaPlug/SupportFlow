
from app.core.security import hash_password, verify_password


def test_password_is_hashed() -> None:
    password = "StrongTestPassword123!"

    hashed_password = hash_password(password)

    assert hashed_password != password
    assert hashed_password.startswith("$argon2id$")


def test_correct_password_is_verified() -> None:
    password = "StrongTestPassword123!"
    hashed_password = hash_password(password)

    assert verify_password(password, hashed_password) is True


def test_incorrect_password_is_rejected() -> None:
    hashed_password = hash_password("StrongTestPassword123!")

    assert verify_password("WrongPassword123!", hashed_password) is False
