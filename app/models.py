from sqlalchemy import (Column, BigInteger, String, Boolean, Integer, Enum,text,
    DateTime, Date, TIMESTAMP, func)
from app.service.database import Base
from sqlalchemy.sql import expression
import enum

class User(Base):
    __tablename__ = "users"
    id = Column(String(255), primary_key=True, index=True, nullable=False, unique=True, default=text("UUID()"))

    email = Column(String(255), unique=True, index=True, nullable=False)

    is_verified = Column(Boolean, nullable=False, server_default=expression.true())
    is_active = Column(Boolean, nullable=False, server_default=expression.true())

    hashed_password = Column(String(255), nullable=False)

    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    username = Column(String(100), unique=True, index=True, nullable=False)
    
    created_at = Column(
        BigInteger,
        nullable=False,
        server_default=text("UNIX_TIMESTAMP(CURRENT_TIMESTAMP(3)) * 1000")
    )

    updated_at = Column(
        BigInteger,
        nullable=False,
        server_default=text("UNIX_TIMESTAMP(CURRENT_TIMESTAMP(3)) * 1000"),
        onupdate=text("UNIX_TIMESTAMP(CURRENT_TIMESTAMP(3)) * 1000")
    )

    reset_token = Column(String(255), nullable=True)
    reset_token_expiry = Column(BigInteger, nullable=True)