from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr

from app.database import get_db
from app.models import User
from app.schemas import UserCreate
from app.auth import get_password_hash, verify_password, create_access_token
from app.utils.logger import logger

router = APIRouter(tags=["Users"])

class UserLogin(BaseModel):
    email: EmailStr
    password: str

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(user: UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.email == user.email).first()
    if db_user:
        logger.warning(f"Registration failed: Email {user.email} already exists.")
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"message": "User already exists"}
        )
    
    hashed_pwd = get_password_hash(user.password)
    new_user = User(email=user.email, hashed_password=hashed_pwd)
    db.add(new_user)
    db.commit()
    
    logger.info(f"User registered successfully: {user.email}")
    return {"message": "User registered successfully"}


@router.post("/login")
def login(user_credentials: UserLogin, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.email == user_credentials.email).first()
    
    if not db_user or not verify_password(user_credentials.password, db_user.hashed_password):
        logger.warning(f"Failed login attempt for email: {user_credentials.email}")
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            content={"message": "Invalid email or password"}
        )
        
    access_token = create_access_token(data={"sub": str(db_user.id)})
    logger.info(f"Successful login for user ID: {db_user.id}")
    
    return {"access_token": access_token, "token_type": "bearer"}
