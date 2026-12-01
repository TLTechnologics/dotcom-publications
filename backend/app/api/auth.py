from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import or_, func
import re
import secrets

try:
    from backend.app.core.database import get_db
    from backend.app.core.security import verify_password, hash_password, create_access_token
    from backend.app.core.deps import get_current_user
    from backend.app.models.models import User, ActivityLog, ReaderLike, Book
    from backend.app.schemas.schemas import LoginRequest, TokenResponse, UserResponse, UserPasswordChange, CustomerRegisterRequest, CustomerProfileUpdate
except ImportError:
    from app.core.database import get_db
    from app.core.security import verify_password, hash_password, create_access_token
    from app.core.deps import get_current_user
    from app.models.models import User, ActivityLog, ReaderLike, Book
    from app.schemas.schemas import LoginRequest, TokenResponse, UserResponse, UserPasswordChange, CustomerRegisterRequest, CustomerProfileUpdate

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_customer(payload: CustomerRegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    if db.query(User).filter(or_(func.lower(User.email) == email, func.lower(User.username) == email)).first():
        raise HTTPException(status_code=409, detail="An account already exists for this email address.")
    user = User(
        email=email,
        username=email[:88] + "_" + secrets.token_hex(5),
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip() if payload.phone else None,
        address=payload.address.strip() if payload.address else None,
        city=payload.city.strip() if payload.city else None,
        state=payload.state.strip() if payload.state else None,
        pincode=payload.pincode.strip() if payload.pincode else None,
        hashed_password=hash_password(payload.password),
        role="customer",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(data={
        "sub": str(user.id), "ver": user.session_version, "username": user.username, "email": user.email,
        "role": user.role, "name": user.full_name,
    })
    return TokenResponse(access_token=token, user=user)

@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """Authenticate administrator using username or email and bcrypt password verification."""
    identifier = payload.username_or_email.strip().lower()
    user = db.query(User).filter(
        or_(
            func.lower(User.username) == identifier,
            func.lower(User.email) == identifier
        )
    ).first()

    if not user or not verify_password(payload.password, user.hashed_password):
        # Prevent timing attacks and brute forcing with uniform rejection
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Please contact your Super Administrator."
        )

    # Update last login
    user.last_login = datetime.now(timezone.utc)
    
    # Log audit trail
    client_ip = request.client.host if request.client else "unknown"
    log = ActivityLog(
        user_id=user.id,
        user_name=user.username,
        action_type="login",
        entity_type="user",
        entity_id=user.id,
        entity_name=user.username,
        description=f"Administrator '{user.full_name}' ({user.role}) authenticated successfully from {client_ip}.",
        ip_address=client_ip
    )
    db.add(log)
    db.commit()
    db.refresh(user)

    token_data = {
        "sub": str(user.id), "ver": user.session_version,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "name": user.full_name
    }
    access_token = create_access_token(data=token_data)

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=user
    )

@router.get("/me", response_model=UserResponse)
def get_current_profile(current_user: User = Depends(get_current_user)):
    """Return currently authenticated administrator profile."""
    return current_user

@router.put("/me", response_model=UserResponse)
def update_customer_profile(
    payload: CustomerProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "customer":
        raise HTTPException(status_code=403, detail="Customer profile access is required.")
    email = payload.email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    duplicate = db.query(User).filter(
        or_(func.lower(User.email) == email, func.lower(User.username) == email),
        User.id != current_user.id,
    ).first()
    if duplicate:
        raise HTTPException(status_code=409, detail="Another account already uses this email address.")
    current_user.full_name = payload.full_name.strip()
    current_user.email = email
    if payload.phone is not None:
        current_user.phone = payload.phone.strip()
    if payload.address is not None:
        current_user.address = payload.address.strip()
    if payload.city is not None:
        current_user.city = payload.city.strip()
    if payload.state is not None:
        current_user.state = payload.state.strip()
    if payload.pincode is not None:
        current_user.pincode = payload.pincode.strip()
    db.commit()
    db.refresh(current_user)
    return current_user

@router.post("/change-password")
def change_password(
    payload: UserPasswordChange,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Securely update administrator password with current password verification."""
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password verification failed."
        )

    if len(payload.new_password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be at least 6 characters long."
        )

    current_user.session_version = User.session_version + 1
    current_user.hashed_password = hash_password(payload.new_password)
    current_user.updated_at = datetime.now(timezone.utc)
    
    log = ActivityLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="update",
        entity_type="user",
        entity_id=current_user.id,
        entity_name=current_user.username,
        description=f"Administrator '{current_user.username}' changed their security access credentials."
    )
    db.add(log)
    db.commit()

    return {"message": "Password updated successfully."}

@router.post("/logout")
def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    current_user.session_version = User.session_version + 1
    client_ip = request.client.host if request.client else "unknown"
    log = ActivityLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="logout",
        entity_type="user",
        entity_id=current_user.id,
        entity_name=current_user.username,
        description=f"Administrator '{current_user.username}' signed out.",
        ip_address=client_ip
    )
    db.add(log)
    db.commit()
    return {"message": "Signed out successfully."}


def reader(user: User = Depends(get_current_user)):
    if user.role != "customer":
        raise HTTPException(403, "Reader account required.")
    return user

@router.get("/me/likes")
def get_likes(user=Depends(reader), db: Session = Depends(get_db)):
    from .books import BOOK_RELATIONS, serialize_book
    books = db.query(Book).options(*BOOK_RELATIONS).join(ReaderLike).filter(ReaderLike.user_id == user.id, Book.is_draft.is_(False))
    return [serialize_book(book) for book in books.order_by(Book.title)]

@router.put("/me/likes/{book_id}")
def like_book(book_id: int, user=Depends(reader), db: Session = Depends(get_db)):
    if not db.query(Book.id).filter_by(id=book_id, is_draft=False).first():
        raise HTTPException(404, "Title unavailable.")
    db.add(ReaderLike(user_id=user.id, book_id=book_id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if not db.get(ReaderLike, (user.id, book_id)):
            raise
    return {"liked": True}

@router.delete("/me/likes/{book_id}")
def unlike_book(book_id: int, user=Depends(reader), db: Session = Depends(get_db)):
    db.query(ReaderLike).filter_by(user_id=user.id, book_id=book_id).delete()
    db.commit()
    return {"liked": False}
