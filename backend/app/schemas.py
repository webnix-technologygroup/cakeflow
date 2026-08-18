from datetime import date,datetime
from decimal import Decimal
from pydantic import BaseModel,EmailStr,Field,model_validator,ConfigDict
from app.models import Role,OrderStatus,DeliveryType,ContactMethod,PaymentMethod
class Login(BaseModel): email:EmailStr; password:str
class UserOut(BaseModel):
 id:int; name:str; email:EmailStr; role:Role; is_active:bool
 model_config=ConfigDict(from_attributes=True)
class UserCreate(BaseModel): name:str=Field(min_length=2,max_length=120); email:EmailStr; password:str=Field(min_length=8); role:Role=Role.MANAGER
class CustomerIn(BaseModel): telegram_id:int; telegram_username:str|None=None; first_name:str; last_name:str|None=None; phone:str|None=None
class CustomerOut(CustomerIn):
 id:int; created_at:datetime; order_count:int=0
 model_config=ConfigDict(from_attributes=True)
class CategoryIn(BaseModel): name:str; description:str|None=None; is_active:bool=True; sort_order:int=0
class ProductIn(BaseModel): category_id:int; name:str; description:str|None=None; base_price:Decimal=Field(gt=0); image_url:str|None=None; is_active:bool=True
class FillingIn(BaseModel): name:str; description:str|None=None; additional_price:Decimal=Field(ge=0); is_active:bool=True
class OrderCreate(BaseModel):
 customer:CustomerIn; product_id:int; filling_id:int; weight:Decimal=Field(gt=0,le=100); quantity:int=Field(default=1,ge=1,le=100); design_description:str=Field(min_length=2,max_length=3000); required_date:date; delivery_type:DeliveryType; delivery_address:str|None=None; contact_method:ContactMethod; payment_method:PaymentMethod=PaymentMethod.CASH; customer_comment:str|None=None; telegram_file_ids:list[str]=[]
 @model_validator(mode="after")
 def validate_order(self):
  if self.required_date<date.today(): raise ValueError("Дата готовности не может быть в прошлом")
  if self.delivery_type==DeliveryType.DELIVERY and not self.delivery_address: raise ValueError("Для доставки укажите адрес")
  return self
class OrderUpdate(BaseModel): final_price:Decimal|None=None; required_date:date|None=None; design_description:str|None=None; delivery_address:str|None=None
class StatusChange(BaseModel): status:OrderStatus; comment:str|None=None
class Assign(BaseModel): manager_id:int|None
class CommentIn(BaseModel): text:str=Field(min_length=1,max_length=3000)
class CatalogOut(BaseModel):
 id:int; name:str; description:str|None=None; is_active:bool
 model_config=ConfigDict(from_attributes=True)
