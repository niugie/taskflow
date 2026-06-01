from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.logging_config import get_logger
from app.models import User
from app.redis_client import blacklist_token, is_token_blacklisted
from app.schemas import MessageResponse, TokenRefreshRequest, TokenResponse, UserCreate, UserLogin, UserResponse
from app.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_token_jti,
    get_token_remaining_seconds,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])
bearer_scheme = HTTPBearer()
logger = get_logger("taskflow.auth")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, request: Request, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email).first():
        logger.warning("注册失败，邮箱已存在 email=%s ip=%s", payload.email, _client_ip(request))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
    if db.query(User).filter(User.username == payload.username).first():
        logger.warning("注册失败，用户名已占用 username=%s ip=%s", payload.username, _client_ip(request))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already taken")

    user = User(
        email=payload.email,
        username=payload.username,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("注册成功 user=%s id=%s ip=%s", user.username, user.id, _client_ip(request))
    return user


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        logger.warning("登录失败 email=%s ip=%s", payload.email, _client_ip(request))
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")

    logger.info("登录成功 user=%s id=%s ip=%s", user.username, user.id, _client_ip(request))
    return TokenResponse(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: TokenRefreshRequest, request: Request):
    try:
        token_payload = decode_token(payload.refresh_token)
        if token_payload.get("type") != "refresh":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
        jti = token_payload.get("jti")
        if jti and is_token_blacklisted(jti):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has been revoked")
        user_id = int(token_payload["sub"])
    except (JWTError, KeyError, ValueError) as exc:
        logger.warning("refresh token 无效 ip=%s", _client_ip(request))
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token") from exc

    logger.info("refresh 成功 user_id=%s ip=%s", user_id, _client_ip(request))
    return TokenResponse(
        access_token=create_access_token(user_id),
        refresh_token=create_refresh_token(user_id),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
):
    token = credentials.credentials
    jti = get_token_jti(token)
    if jti:
        blacklist_token(jti, get_token_remaining_seconds(token))
    logger.info("登出 user=%s ip=%s", current_user.username, _client_ip(request))
    return MessageResponse(message="Logged out successfully")


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user
