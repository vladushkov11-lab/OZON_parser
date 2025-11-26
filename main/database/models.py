from sqlalchemy import ForeignKey, String, ARRAY, text, Text, JSON, BigInteger, Integer, Boolean, Numeric, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
import datetime
from datetime import datetime
from database.database import Base
from sqlalchemy import ForeignKey
class Product(Base):
    link: Mapped[str] = mapped_column(String, unique=True)
    sellers: Mapped[str] = mapped_column(String, unique=False)