from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.settings import APP_NAME
from app.localities import DEFAULT_LOCALITY, LOCALITIES
from app.web.views import templates

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/", response_class=HTMLResponse)
def landing(request: Request, locality: str = DEFAULT_LOCALITY) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "landing.html",
        {
            "app_name": APP_NAME,
            "localities": LOCALITIES,
            "selection": locality if locality in LOCALITIES else DEFAULT_LOCALITY,
        },
    )
