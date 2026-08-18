import secrets
from datetime import date
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Product,Filling,Order,OrderStatus,OrderStatusHistory
async def calculate_price(db:AsyncSession,product_id:int,filling_id:int,weight:Decimal,quantity:int)->Decimal:
 p=await db.get(Product,product_id); f=await db.get(Filling,filling_id)
 if not p or not p.is_active: raise ValueError("Товар недоступен")
 if not f or not f.is_active: raise ValueError("Начинка недоступна")
 return (p.base_price+f.additional_price)*weight*quantity
def public_number(): return f"CF-{date.today():%y%m%d}-{secrets.token_hex(2).upper()}"
async def change_status(db,order,new_status,user_id=None,comment=None):
 old=order.status
 if old==new_status: return order
 order.status=new_status
 db.add(OrderStatusHistory(order_id=order.id,old_status=old,new_status=new_status,changed_by_user_id=user_id,comment=comment))
 await db.flush(); return order
