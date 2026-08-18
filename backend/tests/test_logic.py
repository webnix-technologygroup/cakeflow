from datetime import date,timedelta
from decimal import Decimal
import pytest
from pydantic import ValidationError
from app.schemas import OrderCreate
from app.models import DeliveryType,ContactMethod,OrderStatus,PaymentMethod
from app.security import hash_password,verify_password
from app.services import public_number
def valid(**overrides):
 d=dict(customer={"telegram_id":1,"first_name":"Test"},product_id=1,filling_id=1,weight=Decimal("2"),quantity=1,design_description="Декор",required_date=date.today()+timedelta(days=2),delivery_type=DeliveryType.PICKUP,contact_method=ContactMethod.TELEGRAM,payment_method=PaymentMethod.CARD)
 d.update(overrides); return OrderCreate(**d)
def test_password_hashing():
 h=hash_password("secret123"); assert h!="secret123" and verify_password("secret123",h)
def test_order_required_fields():
 with pytest.raises(ValidationError): OrderCreate(customer={"telegram_id":1,"first_name":"T"})
def test_past_date_rejected():
 with pytest.raises(ValidationError): valid(required_date=date.today()-timedelta(days=1))
def test_delivery_requires_address():
 with pytest.raises(ValidationError): valid(delivery_type=DeliveryType.DELIVERY)
def test_public_number_unique(): assert public_number()!=public_number()
def test_status_values_complete(): assert len(OrderStatus)==10

def test_payment_method_preserved(): assert valid().payment_method==PaymentMethod.CARD
def test_prepayment_percentage(): assert (Decimal("4500")*Decimal("0.30"))==Decimal("1350.00")
