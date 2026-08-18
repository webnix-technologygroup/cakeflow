from datetime import date,timedelta,datetime,timezone
from decimal import Decimal
from pathlib import Path
from fastapi import APIRouter,Depends,HTTPException,Query,UploadFile,File
from sqlalchemy import select,func,or_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
import httpx
from app.database import get_db
from app.config import settings
from app.models import *
from app.schemas import *
from app.security import *
from app.services import calculate_price,public_number,change_status
router=APIRouter(prefix="/api")
STATUS_RU={"NEW":"Новая заявка","WAITING_CONFIRMATION":"Ожидает подтверждения","CONFIRMED":"Подтверждена","WAITING_PREPAYMENT":"Ожидает предоплаты","PAID":"Оплачена","IN_PROGRESS":"Выполняется","READY":"Готова","IN_DELIVERY":"Передана в доставку","COMPLETED":"Завершена","CANCELLED":"Отменена"}
def order_dict(o):
 return {"id":o.id,"public_number":o.public_number,"status":o.status,"weight":o.weight,"quantity":o.quantity,"design_description":o.design_description,"required_date":o.required_date,"delivery_type":o.delivery_type,"delivery_address":o.delivery_address,"contact_method":o.contact_method,"payment_method":o.payment_method,"prepayment_amount":o.prepayment_amount,"payment_claimed_at":o.payment_claimed_at,"payment_confirmed_at":o.payment_confirmed_at,"customer_comment":o.customer_comment,"calculated_price":o.calculated_price,"final_price":o.final_price,"created_at":o.created_at,"customer":{"id":o.customer.id,"first_name":o.customer.first_name,"last_name":o.customer.last_name,"phone":o.customer.phone,"telegram_username":o.customer.telegram_username},"product":{"id":o.product.id,"name":o.product.name},"filling":{"id":o.filling.id,"name":o.filling.name},"manager":({"id":o.assigned_manager.id,"name":o.assigned_manager.name} if o.assigned_manager else None),"attachments":[{"id":x.id,"filename":x.filename,"telegram_file_id":x.telegram_file_id,"file_path":x.file_path} for x in o.attachments]}
def order_opts(): return (selectinload(Order.customer),selectinload(Order.product),selectinload(Order.filling),selectinload(Order.assigned_manager),selectinload(Order.attachments))
@router.post("/auth/login")
async def login(x:Login,db:AsyncSession=Depends(get_db)):
 u=(await db.execute(select(User).where(User.email==x.email.lower()))).scalar_one_or_none()
 if not u or not verify_password(x.password,u.password_hash) or not u.is_active: raise HTTPException(401,"Неверный email или пароль")
 return {"access_token":token(u),"token_type":"bearer","user":UserOut.model_validate(u)}
@router.get("/auth/me",response_model=UserOut)
async def me(u=Depends(current_user)): return u
@router.get("/catalog")
async def catalog(db:AsyncSession=Depends(get_db)):
 cats=(await db.execute(select(Category).options(selectinload(Category.products)).order_by(Category.sort_order))).scalars().unique().all(); fills=(await db.execute(select(Filling).order_by(Filling.name))).scalars().all()
 return {"categories":[{"id":c.id,"name":c.name,"description":c.description,"is_active":c.is_active,"sort_order":c.sort_order,"products":[{"id":p.id,"category_id":p.category_id,"name":p.name,"description":p.description,"base_price":p.base_price,"image_url":p.image_url,"is_active":p.is_active} for p in c.products]} for c in cats],"fillings":[{"id":f.id,"name":f.name,"description":f.description,"additional_price":f.additional_price,"is_active":f.is_active} for f in fills]}
@router.post("/orders",status_code=201)
async def create_order(x:OrderCreate,db:AsyncSession=Depends(get_db)):
 c=(await db.execute(select(Customer).where(Customer.telegram_id==x.customer.telegram_id))).scalar_one_or_none()
 if not c: c=Customer(**x.customer.model_dump()); db.add(c); await db.flush()
 else:
  for k,v in x.customer.model_dump().items(): setattr(c,k,v)
 try: price=await calculate_price(db,x.product_id,x.filling_id,x.weight,x.quantity)
 except ValueError as e: raise HTTPException(400,str(e))
 o=Order(public_number=public_number(),customer_id=c.id,product_id=x.product_id,filling_id=x.filling_id,weight=x.weight,quantity=x.quantity,design_description=x.design_description,required_date=x.required_date,delivery_type=x.delivery_type,delivery_address=x.delivery_address,contact_method=x.contact_method,customer_comment=x.customer_comment,calculated_price=price,payment_method=x.payment_method,prepayment_amount=(price*Decimal("0.30")).quantize(Decimal("0.01")),status=OrderStatus.WAITING_PREPAYMENT)
 db.add(o); await db.flush()
 for fid in x.telegram_file_ids: db.add(OrderAttachment(order_id=o.id,telegram_file_id=fid,filename=f"telegram-{fid[-8:]}.jpg",mime_type="image/jpeg"))
 db.add(OrderStatusHistory(order_id=o.id,old_status=None,new_status=OrderStatus.WAITING_PREPAYMENT,comment="Заказ создан; ожидается предоплата 30%")); await db.commit()
 if settings.telegram_bot_token and settings.telegram_manager_chat_id:
  try:
   async with httpx.AsyncClient() as client: await client.post("https://api.telegram.org/bot" + settings.telegram_bot_token + "/sendMessage",json={"chat_id":settings.telegram_manager_chat_id,"text":f"🧁 Новый заказ {o.public_number}"},timeout=5)
  except Exception: pass
 return {"id":o.id,"public_number":o.public_number,"calculated_price":price,"prepayment_amount":o.prepayment_amount,"payment_method":o.payment_method,"status":o.status}
@router.post("/orders/{oid}/payment/claim")
async def claim_payment(oid:int,telegram_id:int,db:AsyncSession=Depends(get_db)):
 o=(await db.execute(select(Order).where(Order.id==oid).options(selectinload(Order.customer)))).scalar_one_or_none()
 if not o: raise HTTPException(404,"Заказ не найден")
 if o.customer.telegram_id!=telegram_id: raise HTTPException(403,"Нельзя изменить чужой заказ")
 if o.payment_confirmed_at: return {"ok":True,"state":"confirmed"}
 if o.payment_claimed_at: return {"ok":True,"state":"claimed"}
 o.payment_claimed_at=datetime.now(timezone.utc)
 db.add(OrderStatusHistory(order_id=o.id,old_status=o.status,new_status=o.status,comment="Клиент сообщил об оплате предоплаты"))
 await db.commit()
 if settings.telegram_bot_token and settings.telegram_manager_chat_id:
  try:
   async with httpx.AsyncClient() as client: await client.post("https://api.telegram.org/bot"+settings.telegram_bot_token+"/sendMessage",json={"chat_id":settings.telegram_manager_chat_id,"text":f"💳 Клиент сообщил об оплате заказа {o.public_number}. Проверьте предоплату {o.prepayment_amount} ₴ в панели."},timeout=5)
  except Exception: pass
 return {"ok":True,"state":"claimed"}

@router.post("/orders/{oid}/payment/confirm")
async def confirm_payment(oid:int,db:AsyncSession=Depends(get_db),u=Depends(current_user)):
 o=await db.get(Order,oid)
 if not o: raise HTTPException(404,"Заказ не найден")
 if not o.payment_claimed_at: raise HTTPException(400,"Клиент ещё не сообщил об оплате")
 if o.payment_confirmed_at: return {"ok":True,"status":o.status}
 o.payment_confirmed_at=datetime.now(timezone.utc)
 await change_status(db,o,OrderStatus.PAID,u.id,"Предоплата 30% подтверждена менеджером")
 await change_status(db,o,OrderStatus.IN_PROGRESS,u.id,"Заказ передан в производство")
 await db.commit()
 customer=await db.get(Customer,o.customer_id)
 if settings.telegram_bot_token:
  try:
   async with httpx.AsyncClient() as client: await client.post("https://api.telegram.org/bot"+settings.telegram_bot_token+"/sendMessage",json={"chat_id":customer.telegram_id,"text":f"✅ Предоплата по заказу {o.public_number} подтверждена. Заказ уже готовится!"},timeout=5)
  except Exception: pass
 return {"ok":True,"status":o.status}

@router.get("/orders/customer/{telegram_id}")
async def customer_orders(telegram_id:int,db:AsyncSession=Depends(get_db)):
 q=select(Order).join(Customer).where(Customer.telegram_id==telegram_id).options(*order_opts()).order_by(Order.created_at.desc())
 return [order_dict(o) for o in (await db.execute(q)).scalars().unique().all()]
@router.get("/orders")
async def orders(page:int=1,size:int=Query(20,le=100),status:OrderStatus|None=None,search:str|None=None,date_from:date|None=None,date_to:date|None=None,manager_id:int|None=None,sort:str="created_desc",db:AsyncSession=Depends(get_db),u=Depends(current_user)):
 base=select(Order).join(Customer).join(Product)
 if status: base=base.where(Order.status==status)
 if date_from: base=base.where(Order.created_at>=date_from)
 if date_to: base=base.where(Order.created_at<date_to+timedelta(days=1))
 if manager_id: base=base.where(Order.assigned_manager_id==manager_id)
 if search:
  s=f"%{search}%"; base=base.where(or_(Order.public_number.ilike(s),Customer.first_name.ilike(s),Customer.phone.ilike(s),Customer.telegram_username.ilike(s)))
 count=(await db.execute(select(func.count()).select_from(base.subquery()))).scalar()
 order_by=Order.required_date.asc() if sort=="required_asc" else Order.created_at.desc()
 rows=(await db.execute(base.options(*order_opts()).order_by(order_by).offset((page-1)*size).limit(size))).scalars().unique().all()
 return {"items":[order_dict(o) for o in rows],"total":count,"page":page,"size":size,"pages":max(1,(count+size-1)//size)}
@router.get("/orders/{oid}")
async def order_one(oid:int,db:AsyncSession=Depends(get_db),u=Depends(current_user)):
 o=(await db.execute(select(Order).where(Order.id==oid).options(*order_opts()))).scalar_one_or_none()
 if not o: raise HTTPException(404,"Заказ не найден")
 return order_dict(o)
@router.patch("/orders/{oid}")
async def update_order(oid:int,x:OrderUpdate,db:AsyncSession=Depends(get_db),u=Depends(current_user)):
 o=await db.get(Order,oid)
 if not o: raise HTTPException(404,"Заказ не найден")
 for k,v in x.model_dump(exclude_unset=True).items(): setattr(o,k,v)
 await db.commit(); return {"ok":True}
@router.post("/orders/{oid}/status")
async def set_status(oid:int,x:StatusChange,db:AsyncSession=Depends(get_db),u=Depends(current_user)):
 o=await db.get(Order,oid)
 if not o: raise HTTPException(404,"Заказ не найден")
 if x.status in {OrderStatus.PAID,OrderStatus.IN_PROGRESS} and not o.payment_confirmed_at:
  raise HTTPException(400,"Сначала подтвердите предоплату 30% в карточке заказа")
 await change_status(db,o,x.status,u.id,x.comment); await db.commit()
 c=await db.get(Customer,o.customer_id)
 if settings.telegram_bot_token:
  try:
   async with httpx.AsyncClient() as client: await client.post("https://api.telegram.org/bot" + settings.telegram_bot_token + "/sendMessage",json={"chat_id":c.telegram_id,"text":f"Статус заказа {o.public_number} изменён: {STATUS_RU[x.status.value]}"},timeout=5)
  except Exception: pass
 return {"ok":True,"status":o.status}
@router.post("/orders/{oid}/assign")
async def assign(oid:int,x:Assign,db:AsyncSession=Depends(get_db),u=Depends(current_user)):
 o=await db.get(Order,oid)
 if not o: raise HTTPException(404,"Заказ не найден")
 if x.manager_id and not await db.get(User,x.manager_id): raise HTTPException(404,"Менеджер не найден")
 o.assigned_manager_id=x.manager_id; await db.commit(); return {"ok":True}
@router.get("/orders/{oid}/history")
async def history(oid:int,db:AsyncSession=Depends(get_db),u=Depends(current_user)):
 q=select(OrderStatusHistory).where(OrderStatusHistory.order_id==oid).options(selectinload(OrderStatusHistory.changed_by)).order_by(OrderStatusHistory.created_at.desc())
 return [{"id":h.id,"old_status":h.old_status,"new_status":h.new_status,"comment":h.comment,"created_at":h.created_at,"changed_by":h.changed_by.name if h.changed_by else "Система"} for h in (await db.execute(q)).scalars()]
@router.get("/orders/{oid}/comments")
async def comments(oid:int,db:AsyncSession=Depends(get_db),u=Depends(current_user)):
 q=select(OrderComment).where(OrderComment.order_id==oid).options(selectinload(OrderComment.author)).order_by(OrderComment.created_at.desc())
 return [{"id":c.id,"text":c.text,"created_at":c.created_at,"author":c.author.name} for c in (await db.execute(q)).scalars()]
@router.post("/orders/{oid}/comments",status_code=201)
async def add_comment(oid:int,x:CommentIn,db:AsyncSession=Depends(get_db),u=Depends(current_user)):
 if not await db.get(Order,oid): raise HTTPException(404,"Заказ не найден")
 c=OrderComment(order_id=oid,author_id=u.id,text=x.text); db.add(c); await db.commit(); return {"id":c.id}
@router.post("/orders/{oid}/attachments",status_code=201)
async def upload(oid:int,file:UploadFile=File(...),db:AsyncSession=Depends(get_db),u=Depends(current_user)):
 if file.content_type not in {"image/jpeg","image/png","image/webp"}: raise HTTPException(415,"Разрешены JPG, PNG, WebP")
 data=await file.read(settings.max_upload_mb*1024*1024+1)
 if len(data)>settings.max_upload_mb*1024*1024: raise HTTPException(413,"Файл слишком большой")
 import secrets; safe=f"{secrets.token_hex(12)}.{file.content_type.split('/')[-1]}"; Path("uploads").mkdir(exist_ok=True); Path("uploads",safe).write_bytes(data)
 a=OrderAttachment(order_id=oid,file_path=f"/uploads/{safe}",filename=Path(file.filename or 'image').name,mime_type=file.content_type); db.add(a); await db.commit(); return {"id":a.id,"path":a.file_path}
@router.get("/customers")
async def customers(search:str|None=None,page:int=1,size:int=20,db:AsyncSession=Depends(get_db),u=Depends(current_user)):
 q=select(Customer,func.count(Order.id)).outerjoin(Order).group_by(Customer.id)
 if search:
  s=f"%{search}%"; q=q.where(or_(Customer.first_name.ilike(s),Customer.phone.ilike(s),Customer.telegram_username.ilike(s)))
 rows=(await db.execute(q.order_by(Customer.created_at.desc()).offset((page-1)*size).limit(size))).all()
 return [{"id":c.id,"telegram_id":c.telegram_id,"telegram_username":c.telegram_username,"first_name":c.first_name,"last_name":c.last_name,"phone":c.phone,"created_at":c.created_at,"order_count":n} for c,n in rows]
@router.get("/customers/{cid}")
async def customer(cid:int,db:AsyncSession=Depends(get_db),u=Depends(current_user)):
 c=await db.get(Customer,cid)
 if not c: raise HTTPException(404,"Клиент не найден")
 orders=(await db.execute(select(Order).where(Order.customer_id==cid).options(*order_opts()).order_by(Order.created_at.desc()))).scalars().unique().all()
 return {"customer":{"id":c.id,"first_name":c.first_name,"last_name":c.last_name,"phone":c.phone,"telegram_username":c.telegram_username},"orders":[order_dict(o) for o in orders]}

# Catalog CRUD
def entity_dict(x): return {c.name:getattr(x,c.name) for c in x.__table__.columns}
@router.post("/catalog/categories",status_code=201)
async def category_create(x:CategoryIn,db:AsyncSession=Depends(get_db),u=Depends(roles(Role.OWNER,Role.MANAGER))):
 o=Category(**x.model_dump()); db.add(o); await db.commit(); await db.refresh(o); return entity_dict(o)
@router.patch("/catalog/categories/{eid}")
async def category_update(eid:int,x:CategoryIn,db:AsyncSession=Depends(get_db),u=Depends(roles(Role.OWNER,Role.MANAGER))):
 o=await db.get(Category,eid)
 if not o: raise HTTPException(404,"Категория не найдена")
 for k,v in x.model_dump().items(): setattr(o,k,v)
 await db.commit(); return entity_dict(o)
@router.delete("/catalog/categories/{eid}")
async def category_delete(eid:int,db:AsyncSession=Depends(get_db),u=Depends(roles(Role.OWNER))):
 o=await db.get(Category,eid)
 if not o: raise HTTPException(404,"Категория не найдена")
 o.is_active=False; await db.commit(); return {"ok":True}
@router.post("/catalog/products",status_code=201)
async def product_create(x:ProductIn,db:AsyncSession=Depends(get_db),u=Depends(roles(Role.OWNER,Role.MANAGER))):
 o=Product(**x.model_dump()); db.add(o); await db.commit(); await db.refresh(o); return entity_dict(o)
@router.patch("/catalog/products/{eid}")
async def product_update(eid:int,x:ProductIn,db:AsyncSession=Depends(get_db),u=Depends(roles(Role.OWNER,Role.MANAGER))):
 o=await db.get(Product,eid)
 if not o: raise HTTPException(404,"Товар не найден")
 for k,v in x.model_dump().items(): setattr(o,k,v)
 await db.commit(); return entity_dict(o)
@router.delete("/catalog/products/{eid}")
async def product_delete(eid:int,db:AsyncSession=Depends(get_db),u=Depends(roles(Role.OWNER))):
 o=await db.get(Product,eid)
 if not o: raise HTTPException(404,"Товар не найден")
 o.is_active=False; await db.commit(); return {"ok":True}
@router.post("/catalog/fillings",status_code=201)
async def filling_create(x:FillingIn,db:AsyncSession=Depends(get_db),u=Depends(roles(Role.OWNER,Role.MANAGER))):
 o=Filling(**x.model_dump()); db.add(o); await db.commit(); await db.refresh(o); return entity_dict(o)
@router.patch("/catalog/fillings/{eid}")
async def filling_update(eid:int,x:FillingIn,db:AsyncSession=Depends(get_db),u=Depends(roles(Role.OWNER,Role.MANAGER))):
 o=await db.get(Filling,eid)
 if not o: raise HTTPException(404,"Начинка не найдена")
 for k,v in x.model_dump().items(): setattr(o,k,v)
 await db.commit(); return entity_dict(o)
@router.delete("/catalog/fillings/{eid}")
async def filling_delete(eid:int,db:AsyncSession=Depends(get_db),u=Depends(roles(Role.OWNER))):
 o=await db.get(Filling,eid)
 if not o: raise HTTPException(404,"Начинка не найдена")
 o.is_active=False; await db.commit(); return {"ok":True}
@router.get("/users")
async def users(db:AsyncSession=Depends(get_db),u=Depends(current_user)):
 return [UserOut.model_validate(x) for x in (await db.execute(select(User).order_by(User.name))).scalars()]
@router.post("/users",status_code=201)
async def user_create(x:UserCreate,db:AsyncSession=Depends(get_db),u=Depends(roles(Role.OWNER))):
 if (await db.execute(select(User).where(User.email==x.email.lower()))).scalar_one_or_none(): raise HTTPException(409,"Email уже используется")
 o=User(name=x.name,email=x.email.lower(),password_hash=hash_password(x.password),role=x.role,is_active=True); db.add(o); await db.commit(); await db.refresh(o); return UserOut.model_validate(o)
@router.patch("/users/{uid}")
async def user_update(uid:int,role:Role|None=None,is_active:bool|None=None,db:AsyncSession=Depends(get_db),u=Depends(roles(Role.OWNER))):
 o=await db.get(User,uid)
 if not o: raise HTTPException(404,"Сотрудник не найден")
 if uid==u.id and is_active is False: raise HTTPException(400,"Нельзя заблокировать себя")
 if role is not None: o.role=role
 if is_active is not None: o.is_active=is_active
 await db.commit(); return UserOut.model_validate(o)
@router.get("/analytics")
async def analytics(date_from:date|None=None,date_to:date|None=None,db:AsyncSession=Depends(get_db),u=Depends(current_user)):
 start=date_from or date.today()-timedelta(days=29); end=date_to or date.today()
 q=select(Order).where(func.date(Order.created_at)>=start,func.date(Order.created_at)<=end)
 rows=(await db.execute(q)).scalars().all(); counts={s.value:0 for s in OrderStatus}
 for o in rows: counts[o.status.value]+=1
 total=sum((o.final_price or o.calculated_price) for o in rows if o.status==OrderStatus.COMPLETED)
 daily=(await db.execute(select(func.date(Order.created_at),func.count()).where(func.date(Order.created_at)>=start,func.date(Order.created_at)<=end).group_by(func.date(Order.created_at)).order_by(func.date(Order.created_at)))).all()
 recent=(await db.execute(select(Order).options(*order_opts()).order_by(Order.created_at.desc()).limit(6))).scalars().unique().all()
 return {"new_orders":counts["NEW"],"in_progress":counts["IN_PROGRESS"],"ready":counts["READY"],"completed":counts["COMPLETED"],"cancelled":counts["CANCELLED"],"completed_revenue":total,"by_status":counts,"daily":[{"date":str(d),"count":n} for d,n in daily],"recent_orders":[order_dict(o) for o in recent]}
