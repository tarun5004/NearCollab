from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, HTMLResponse

from app.settings import APP_NAME, WEB_DIR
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



@router.get("/service-worker.js")
def service_worker():
    return FileResponse(
        WEB_DIR / "static" / "service-worker.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache"},
    )
