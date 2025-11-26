from sqlalchemy import select
from typing import List, Dict, Any, Optional
from sqlalchemy.exc import SQLAlchemyError
from database.models import Product
from database.base import connection
from datetime import timedelta
from datetime import datetime
from random import randint
import random
@connection
async def add_product(session, link, sellers) -> Optional[Product]:
    try:
        new_product = Product(link = link, sellers = sellers)
        session.add(new_product)
        await session.commit()
        return None
    except SQLAlchemyError as e:
        return (f"Ошибка: {e}")
    