import enum
from datetime import date,datetime
from decimal import Decimal
from sqlalchemy import String,Text,Boolean,Integer,BigInteger,DateTime,Date,Numeric,ForeignKey,Enum,func
from sqlalchemy.orm import DeclarativeBase,Mapped,mapped_column,relationship
class Base(DeclarativeBase): pass
class Role(str,enum.Enum): OWNER="OWNER"; MANAGER="MANAGER"
class OrderStatus(str,enum.Enum):
 NEW="NEW"; WAITING_CONFIRMATION="WAITING_CONFIRMATION"; CONFIRMED="CONFIRMED"; WAITING_PREPAYMENT="WAITING_PREPAYMENT"; PAID="PAID"; IN_PROGRESS="IN_PROGRESS"; READY="READY"; IN_DELIVERY="IN_DELIVERY"; COMPLETED="COMPLETED"; CANCELLED="CANCELLED"
class DeliveryType(str,enum.Enum): DELIVERY="DELIVERY"; PICKUP="PICKUP"
class ContactMethod(str,enum.Enum): TELEGRAM="TELEGRAM"; PHONE="PHONE"; WHATSAPP="WHATSAPP"
class PaymentMethod(str,enum.Enum): CASH="CASH"; CARD="CARD"
class Timestamp:
 created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())
 updated_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now(),onupdate=func.now())
class User(Timestamp,Base):
 __tablename__="users"; id:Mapped[int]=mapped_column(primary_key=True); name:Mapped[str]=mapped_column(String(120)); email:Mapped[str]=mapped_column(String(255),unique=True,index=True); password_hash:Mapped[str]=mapped_column(String(255)); role:Mapped[Role]=mapped_column(Enum(Role)); is_active:Mapped[bool]=mapped_column(Boolean,default=True)
class Customer(Timestamp,Base):
 __tablename__="customers"; id:Mapped[int]=mapped_column(primary_key=True); telegram_id:Mapped[int]=mapped_column(BigInteger,unique=True,index=True); telegram_username:Mapped[str|None]=mapped_column(String(64)); first_name:Mapped[str]=mapped_column(String(120)); last_name:Mapped[str|None]=mapped_column(String(120)); phone:Mapped[str|None]=mapped_column(String(32)); orders:Mapped[list["Order"]]=relationship(back_populates="customer")
class Category(Base):
 __tablename__="categories"; id:Mapped[int]=mapped_column(primary_key=True); name:Mapped[str]=mapped_column(String(120),unique=True); description:Mapped[str|None]=mapped_column(Text); is_active:Mapped[bool]=mapped_column(Boolean,default=True); sort_order:Mapped[int]=mapped_column(Integer,default=0); products:Mapped[list["Product"]]=relationship(back_populates="category")
class Product(Timestamp,Base):
 __tablename__="products"; id:Mapped[int]=mapped_column(primary_key=True); category_id:Mapped[int]=mapped_column(ForeignKey("categories.id")); name:Mapped[str]=mapped_column(String(160)); description:Mapped[str|None]=mapped_column(Text); base_price:Mapped[Decimal]=mapped_column(Numeric(12,2)); image_url:Mapped[str|None]=mapped_column(String(500)); is_active:Mapped[bool]=mapped_column(Boolean,default=True); category:Mapped[Category]=relationship(back_populates="products")
class Filling(Base):
 __tablename__="fillings"; id:Mapped[int]=mapped_column(primary_key=True); name:Mapped[str]=mapped_column(String(120),unique=True); description:Mapped[str|None]=mapped_column(Text); additional_price:Mapped[Decimal]=mapped_column(Numeric(12,2),default=0); is_active:Mapped[bool]=mapped_column(Boolean,default=True)
class Order(Timestamp,Base):
 __tablename__="orders"; id:Mapped[int]=mapped_column(primary_key=True); public_number:Mapped[str]=mapped_column(String(24),unique=True,index=True); customer_id:Mapped[int]=mapped_column(ForeignKey("customers.id"),index=True); product_id:Mapped[int]=mapped_column(ForeignKey("products.id")); assigned_manager_id:Mapped[int|None]=mapped_column(ForeignKey("users.id")); status:Mapped[OrderStatus]=mapped_column(Enum(OrderStatus),default=OrderStatus.NEW,index=True); weight:Mapped[Decimal]=mapped_column(Numeric(6,2)); quantity:Mapped[int]=mapped_column(Integer,default=1); filling_id:Mapped[int]=mapped_column(ForeignKey("fillings.id")); design_description:Mapped[str]=mapped_column(Text); required_date:Mapped[date]=mapped_column(Date,index=True); delivery_type:Mapped[DeliveryType]=mapped_column(Enum(DeliveryType)); delivery_address:Mapped[str|None]=mapped_column(Text); contact_method:Mapped[ContactMethod]=mapped_column(Enum(ContactMethod)); payment_method:Mapped[PaymentMethod]=mapped_column(Enum(PaymentMethod),default=PaymentMethod.CASH); prepayment_amount:Mapped[Decimal]=mapped_column(Numeric(12,2),default=0); payment_claimed_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True)); payment_confirmed_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True)); customer_comment:Mapped[str|None]=mapped_column(Text); calculated_price:Mapped[Decimal]=mapped_column(Numeric(12,2)); final_price:Mapped[Decimal|None]=mapped_column(Numeric(12,2)); customer:Mapped[Customer]=relationship(back_populates="orders"); product:Mapped[Product]=relationship(); filling:Mapped[Filling]=relationship(); assigned_manager:Mapped[User|None]=relationship(); attachments:Mapped[list["OrderAttachment"]]=relationship(cascade="all, delete-orphan"); comments:Mapped[list["OrderComment"]]=relationship(cascade="all, delete-orphan"); history:Mapped[list["OrderStatusHistory"]]=relationship(cascade="all, delete-orphan")
class OrderAttachment(Base):
 __tablename__="order_attachments"; id:Mapped[int]=mapped_column(primary_key=True); order_id:Mapped[int]=mapped_column(ForeignKey("orders.id")); telegram_file_id:Mapped[str|None]=mapped_column(String(255)); file_path:Mapped[str|None]=mapped_column(String(500)); filename:Mapped[str]=mapped_column(String(255)); mime_type:Mapped[str]=mapped_column(String(100)); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())
class OrderComment(Base):
 __tablename__="order_comments"; id:Mapped[int]=mapped_column(primary_key=True); order_id:Mapped[int]=mapped_column(ForeignKey("orders.id")); author_id:Mapped[int]=mapped_column(ForeignKey("users.id")); text:Mapped[str]=mapped_column(Text); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now()); author:Mapped[User]=relationship()
class OrderStatusHistory(Base):
 __tablename__="order_status_history"; id:Mapped[int]=mapped_column(primary_key=True); order_id:Mapped[int]=mapped_column(ForeignKey("orders.id")); old_status:Mapped[OrderStatus|None]=mapped_column(Enum(OrderStatus)); new_status:Mapped[OrderStatus]=mapped_column(Enum(OrderStatus)); changed_by_user_id:Mapped[int|None]=mapped_column(ForeignKey("users.id")); comment:Mapped[str|None]=mapped_column(Text); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now()); changed_by:Mapped[User|None]=relationship()
