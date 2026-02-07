from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError
from fastapi import HTTPException, status, Depends
import time
from sqlalchemy.orm import Session
from app.service.database import get_db
from app.models import User
import os

# ✅ CREATE JWT
def create_jwt_token(
    user_id: str,
    user_email: str,
    username: str = None
) -> str:
    now = int(time.time())
    secret_key :str = os.getenv("SECRET_KEY")
    issuer: str = "debugger-backend"
    audience: str = "debugger-frontend"
    algorithm: str = os.getenv("JWT_ALGORITHM")
    expires_in_seconds: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES")) * 3600  # 30 days

    payload = {
        "user_id": user_id,
        "user_email": user_email,
        "username": username or user_email.split("@")[0],
        "iat": now,
        "nbf": now,
        "exp": now + expires_in_seconds,
        "iss": issuer,
        "aud": audience,
    }

    token = jwt.encode(
        payload,
        secret_key,
        algorithm=algorithm,
    )

    return token


# ✅ VERIFY JWT & RETURN USER DATA
def verify_jwt_token(
    token: str

) -> dict:
    try:

        secret_key = os.getenv("SECRET_KEY")
        issuer: str = "debugger-backend"
        audience: str = "debugger-frontend"
        algorithm: str = os.getenv("JWT_ALGORITHM")

        payload = jwt.decode(
            token,
            secret_key,
            algorithms=[algorithm],
            audience=audience,
            issuer=issuer,
        )

        return payload

    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred",
        )


#
#
#
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    try:
        payload = verify_jwt_token(token)
        user_id = payload["user_id"]
        user_email = payload["user_email"]

        if user_id is None or user_email is None:
            raise HTTPException(status_code=401, detail="Invalid token, try logging in again")

        return payload

    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )