from datetime import datetime,timedelta,timezone
import jwt
from pwdlib import PasswordHash
from fastapi import Depends,HTTPException,status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import settings
from app.database import get_db
from app.models import User,Role
ph=PasswordHash.recommended(); oauth=OAuth2PasswordBearer(tokenUrl="/api/auth/login")
def hash_password(v): return ph.hash(v)
def verify_password(v,h): return ph.verify(v,h)
def token(user): return jwt.encode({"sub":str(user.id),"role":user.role.value,"exp":datetime.now(timezone.utc)+timedelta(minutes=settings.jwt_expire_minutes)},settings.jwt_secret,algorithm="HS256")
async def current_user(raw:str=Depends(oauth),db:AsyncSession=Depends(get_db)):
 try: uid=int(jwt.decode(raw,settings.jwt_secret,algorithms=["HS256"])["sub"])
 except Exception: raise HTTPException(status.HTTP_401_UNAUTHORIZED,"Недействительный токен")
 u=await db.get(User,uid)
 if not u or not u.is_active: raise HTTPException(status.HTTP_401_UNAUTHORIZED,"Пользователь заблокирован")
 return u
def roles(*allowed):
 async def dep(u:User=Depends(current_user)):
  if u.role not in allowed: raise HTTPException(403,"Недостаточно прав")
  return u
 return dep
