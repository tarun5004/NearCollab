from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.settings import APP_NAME, WEB_DIR

router = APIRouter()
templates = Jinja2Templates(directory=WEB_DIR / "templates")
LOCALITIES = ("Noida", "Greater Noida", "Delhi", "Ghaziabad")


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/", response_class=HTMLResponse)
def landing(request: Request, locality: str = LOCALITIES[0]) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "landing.html",
        {
            "app_name": APP_NAME,
            "localities": LOCALITIES,
            "selection": locality if locality in LOCALITIES else LOCALITIES[0],
            "preview": locality in LOCALITIES and "locality" in request.query_params,
        },
    )
