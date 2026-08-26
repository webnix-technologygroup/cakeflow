import asyncio
from datetime import date,timedelta
from decimal import Decimal
from sqlalchemy import select
from app.database import Session
from app.config import settings
from app.models import *
from app.security import hash_password
async def seed():
 async with Session() as db:
  u=(await db.execute(select(User).where(User.email==settings.admin_email.lower()))).scalar_one_or_none()
  if u:
   u.password_hash=hash_password(settings.admin_password)
   await db.commit()
   print("Admin password reset")
   return
  owner=User(name=settings.admin_name,email=settings.admin_email.lower(),password_hash=hash_password(settings.admin_password),role=Role.OWNER,is_active=True)
  manager=User(name="Анна Менеджер",email=settings.manager_email.lower(),password_hash=hash_password(settings.manager_password),role=Role.MANAGER,is_active=True); db.add_all([owner,manager]); await db.flush()
  cats=[Category(name="Торты",description="Праздничные торты на заказ",sort_order=1),Category(name="Капкейки",description="Наборы нежных капкейков",sort_order=2),Category(name="Десерты",description="Порционные десерты",sort_order=3)]; db.add_all(cats); await db.flush()
  products=[Product(category_id=cats[0].id,name="Бисквитный торт",description="Воздушный бисквит и крем",base_price=Decimal("1900")),Product(category_id=cats[0].id,name="Медовик",description="Тонкие медовые коржи",base_price=Decimal("2100")),Product(category_id=cats[0].id,name="Красный бархат",description="Шоколадный бисквит и крем-чиз",base_price=Decimal("2300")),Product(category_id=cats[1].id,name="Капкейки классические",description="Набор от 6 штук",base_price=Decimal("450")),Product(category_id=cats[1].id,name="Капкейки шоколадные",description="Насыщенный шоколад",base_price=Decimal("490")),Product(category_id=cats[2].id,name="Трайфл",description="Десерт в стаканчике",base_price=Decimal("380"))]; db.add_all(products)
  fills=[Filling(name="Ваниль-ягоды",description="Ванильный крем и ягодное конфи",additional_price=Decimal("250")),Filling(name="Шоколад-вишня",description="Ганаш и вишнёвое конфи",additional_price=Decimal("350")),Filling(name="Солёная карамель",description="Карамель и арахис",additional_price=Decimal("300")),Filling(name="Лимон-малина",description="Курд и малина",additional_price=Decimal("300")),Filling(name="Классический крем-чиз",description="Нежный сливочный крем",additional_price=Decimal("0"))]; db.add_all(fills); await db.flush()
  customers=[Customer(telegram_id=1000001,telegram_username="maria_demo",first_name="Мария",last_name="Иванова",phone="+380501112233"),Customer(telegram_id=1000002,telegram_username="alex_demo",first_name="Алекс",last_name="Петров",phone="+380671234567")]; db.add_all(customers); await db.flush()
  statuses=[OrderStatus.NEW,OrderStatus.CONFIRMED,OrderStatus.IN_PROGRESS,OrderStatus.READY,OrderStatus.COMPLETED,OrderStatus.CANCELLED]
  for i,s in enumerate(statuses):
   o=Order(public_number=f"CF-DEMO-{i+1:03}",customer_id=customers[i%2].id,product_id=products[i%len(products)].id,filling_id=fills[i%len(fills)].id,assigned_manager_id=manager.id if i else None,status=s,weight=Decimal("2.0"),quantity=1,design_description="Пастельное оформление с ягодами",required_date=date.today()+timedelta(days=i+2),delivery_type=DeliveryType.DELIVERY if i%2 else DeliveryType.PICKUP,delivery_address="ул. Демо, 12" if i%2 else None,contact_method=ContactMethod.TELEGRAM,payment_method=PaymentMethod.CARD if i%2 else PaymentMethod.CASH,prepayment_amount=(Decimal("4500")+i*200)*Decimal("0.30"),calculated_price=Decimal("4500")+i*200,final_price=Decimal("4700")+i*200 if s==OrderStatus.COMPLETED else None)
   db.add(o); await db.flush(); db.add(OrderStatusHistory(order_id=o.id,old_status=None,new_status=s,changed_by_user_id=manager.id,comment="Демо-данные"))
  await db.commit(); print("Demo data created")
if __name__=="__main__": asyncio.run(seed())
