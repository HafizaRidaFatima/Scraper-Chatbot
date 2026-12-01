from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.auth import create_token, hash_password, verify_password
from backend.config.settings import JWT_SECRET_KEY
from backend.database.connection import get_db
from backend.database.models import user as User
from backend.schemas.login import (
    LoginRequest,
    LoginResponse,
    SignupRequest,
    SignupResponse,
)

router = APIRouter()


@router.post("/signup", response_model=SignupResponse, status_code=201)
def signup(credentials: SignupRequest, db: Session = Depends(get_db)) -> SignupResponse:
    existing_user = (
        db.query(User)
        .filter(
            (User.email == credentials.email)
            | (User.username == credentials.username)
        )
        .first()
    )
    if existing_user is not None:
        raise HTTPException(
            status_code=409,
            detail="An account with that email or username already exists",
        )

    new_user = User(
        username=credentials.username,
        email=credentials.email,
        hashed_password=hash_password(credentials.password),
    )
    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An account with that email or username already exists",
        ) from None
    db.refresh(new_user)
    return SignupResponse(
        id=new_user.id,
        username=new_user.username,
        email=new_user.email,
    )


@router.post("/login", response_model=LoginResponse)
def login(credentials: LoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    db_user = db.query(User).filter(User.email == credentials.email).first()

    if (
        db_user is None
        or db_user.hashed_password is None
        or not verify_password(credentials.password, db_user.hashed_password)
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    if not JWT_SECRET_KEY:
        raise HTTPException(
            status_code=500,
            detail="JWT_SECRET_KEY must be configured",
        )

    return LoginResponse(access_token=create_token(db_user.id))
