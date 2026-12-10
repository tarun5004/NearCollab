from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.features.bookings.presentation import router as bookings_router
from app.features.campaigns.presentation import router as campaigns_router
from app.features.creators.presentation import router as creators_router
from app.features.feed.presentation import router as feed_router
from app.features.identity.presentation import router as identity_router
from app.features.notifications.presentation import router as notifications_router
from app.features.payments.presentation import router as payments_router
from app.settings import APP_NAME, WEB_DIR
from app.web.routes import router

app = FastAPI(title=APP_NAME, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
app.include_router(router)
app.include_router(identity_router)
app.include_router(feed_router)
app.include_router(creators_router)
app.include_router(campaigns_router)
app.include_router(notifications_router)
app.include_router(bookings_router)
app.include_router(payments_router)
