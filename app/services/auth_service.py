
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.core.tokens import create_access_token
from app.models.user import User
from app.schemas.user import UserLogin


def authenticate_user(db: Session, credentials: UserLogin) -> User | None:
    email = str(credentials.email).lower()

    user = db.scalar(
        select(User).where(User.email == email)
    )

    if user is None:
        return None

    if not verify_password(credentials.password, user.hashed_password):
        return None

    if not user.is_active:
        return None

    return user


def create_user_access_token(user: User) -> str:
    return create_access_token(str(user.id))
