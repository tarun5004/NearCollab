from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.settings import APP_NAME, WEB_DIR
from app.web.routes import router

app = FastAPI(title=APP_NAME, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
app.include_router(router)
