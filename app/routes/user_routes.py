from fastapi import APIRouter, Depends, HTTPException, status, Header
from sqlalchemy.orm import Session
from passlib.context import CryptContext

from app.service.database import SessionLocal
from app.models import User
from app.schemas import UserCreate, UserLogin, UserResponse, ForgetPasswordRequest, ResetPasswordRequest, ChangePasswordRequest, UpdateProfileRequest
from app.service.auth import create_jwt_token, verify_jwt_token
from app.service.random_generate_string import generate_random_string
try:
    from app.service.email_service import send_reset_email
except ImportError:
    send_reset_email = None

import time

router = APIRouter()
pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")



def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
        

@router.post("/register", response_model=UserResponse)
def register(data: UserCreate, db: Session = Depends(get_db)):
    from app.service.user_utils import create_user_response

    # check if email exists
    existing = db.query(User).filter(User.email == data.email).first()
    if existing:
        raise HTTPException(status_code= status.HTTP_400_BAD_REQUEST , detail= "Email already registered")

    hashed_pw = pwd.hash(data.password)

    new_user = User(
        first_name=data.first_name,
        last_name=data.last_name,
        username = data.username,
        email=data.email,
        hashed_password=hashed_pw,
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    # Generate token and return user info for immediate login
    token = create_jwt_token(new_user.id, new_user.email)
    user_info = create_user_response(new_user)

    return {
        "access_token": token,
        "token_type": "bearer",
        "user_info": user_info,
        **new_user.__dict__
    }


@router.post("/login")
def login(data: UserLogin, db: Session = Depends(get_db)):
    from app.service.user_utils import create_user_response

    user = None
    if data.email:
        user = db.query(User).filter(User.email == data.email).first()
    elif data.username:
        user = db.query(User).filter(User.username == data.username).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User not found")

    if not pwd.verify(data.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect password")

    if not user.is_active:
        raise HTTPException(status_code= status.HTTP_403_FORBIDDEN, detail="Account deactivated")

    token = create_jwt_token(user.id, user.email)
    user_info = create_user_response(user)
    
    return {
        "access_token": token,
        "token_type": "bearer",
        "user_info": user_info
    }


@router.post("/forget-password")
async def forget_password(data: ForgetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    # Generate reset token
    reset_token = generate_random_string(32)
    expiry = int(time.time() * 1000) + (15 * 60 * 1000)  # 15 minutes from now

    user.reset_token = reset_token
    user.reset_token_expiry = expiry
    db.commit()

    # Send email with reset link
    reset_link = f"http://localhost:3000/reset-password?token={reset_token}"
    try:
        if send_reset_email:
            await send_reset_email(data.email, reset_link)
        else:
            print(f"Email service not available. Reset link: {reset_link}")
    except Exception as e:
        # Log the error but don't fail the request
        print(f"Failed to send email: {e}")
        # In production, you might want to use a proper logging system

    return {"message": "Password reset link sent to your email"}


@router.post("/reset-password")
def reset_password(data: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.reset_token == data.token).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid token")

    current_time = int(time.time() * 1000)
    if not user.reset_token_expiry or user.reset_token_expiry < current_time:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Token expired")

    # Hash new password
    hashed_pw = pwd.hash(data.password)
    user.hashed_password = hashed_pw
    user.reset_token = None
    user.reset_token_expiry = None
    db.commit()

    return {"message": "Password reset successfully"}


@router.post("/change-password")
def change_password(data: ChangePasswordRequest, authorization: str = Header(None), db: Session = Depends(get_db)):
    """Change password for authenticated user"""
    from app.service.auth import verify_jwt_token
    
    if not authorization:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing authorization header")
    
    try:
        # Extract bearer token
        parts = authorization.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authorization header")
        
        token = parts[1]
        payload = verify_jwt_token(token)
        user_id = payload.get("user_id")
        
        if not user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        
        # Get user from database
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
        # Verify current password
        if not pwd.verify(data.current_password, user.hashed_password):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Current password is incorrect")
        
        # Update password - DIRECT DATABASE UPDATE
        print(f"[DB] Updating password for user_id={user.id} in MySQL database")
        hashed_pw = pwd.hash(data.new_password)
        user.hashed_password = hashed_pw
        db.commit()  # Direct SQL UPDATE query to MySQL
        print(f"[DB] ✓ Password updated successfully in database for user: {user.username}")
        
        return {"message": "Password changed successfully"}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/update-profile")
def update_profile(data: UpdateProfileRequest, authorization: str = Header(None), db: Session = Depends(get_db)):
    """Update user profile (username, first name, last name)"""
    from app.service.user_utils import create_user_response
    
    if not authorization:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing authorization header")
    
    try:
        # Extract bearer token
        parts = authorization.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authorization header")
        
        token = parts[1]
        payload = verify_jwt_token(token)
        user_id = payload.get("user_id")
        
        if not user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        
        # Get user from database
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
        # Check if username is taken (if updating username)
        if data.username and data.username != user.username:
            print(f"[DB] Checking if username '{data.username}' is available in MySQL database")
            existing = db.query(User).filter(User.username == data.username).first()
            if existing:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already taken")
            print(f"[DB] Username available, updating user_id={user.id}")
            user.username = data.username
        
        # Update other fields
        if data.first_name:
            user.first_name = data.first_name
        if data.last_name:
            user.last_name = data.last_name
        
        print(f"[DB] Executing SQL UPDATE on MySQL database for user_id={user.id}")
        db.commit()  # Direct SQL UPDATE query to MySQL
        db.refresh(user)  # Reload from database to verify
        print(f"[DB] ✓ Profile updated successfully in database: username={user.username}")
        
        user_info = create_user_response(user)
        return {
            "message": "Profile updated successfully",
            "user": user_info
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/test")
def test_user_api():
    """Test endpoint for user API availability"""
    return {
        "message": "User API is running",
        "status": "online"
    }

