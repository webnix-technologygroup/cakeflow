from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from app.config import settings
from app.api import router
app=FastAPI(title="CakeFlow API",version="1.0.0",description="API управления заказами кондитерской")
app.add_middleware(CORSMiddleware,allow_origins=settings.cors_list,allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
app.include_router(router)
Path("uploads").mkdir(exist_ok=True); app.mount("/uploads",StaticFiles(directory="uploads"),name="uploads")
@app.get("/health",tags=["system"])
async def health(): return {"status":"ok"}
@app.exception_handler(ValueError)
async def value_error(_:Request,e:ValueError): return JSONResponse(status_code=400,content={"detail":str(e)})
