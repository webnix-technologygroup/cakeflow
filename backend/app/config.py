from pydantic_settings import BaseSettings,SettingsConfigDict
class Settings(BaseSettings):
 database_url:str="postgresql+asyncpg://cakeflow:cakeflow@db:5432/cakeflow"
 jwt_secret:str="dev-secret-change-me"
 jwt_expire_minutes:int=60
 cors_origins:str="http://localhost:3000"
 admin_name:str="Владелец"
 admin_email:str="owner@example.com"
 admin_password:str="Owner123!"
 manager_email:str="manager@example.com"
 manager_password:str="Manager123!"
 telegram_bot_token:str=""
 telegram_manager_chat_id:str=""
 max_upload_mb:int=8
 model_config=SettingsConfigDict(env_file=".env",extra="ignore")
 @property
 def cors_list(self): return [x.strip() for x in self.cors_origins.split(',')]
settings=Settings()
