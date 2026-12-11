from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, HTMLResponse

from app.features.identity.application import preview_enabled
from app.settings import APP_NAME, WEB_DIR
from app.localities import DEFAULT_LOCALITY, LOCALITIES
from app.web.views import templates

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def public_page(request: Request, page: str, locality: str) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "landing.html" if page == "home" else "role-entry.html",
        {
            "app_name": APP_NAME,
            "page": page,
            "preview_enabled": preview_enabled(),
            "localities": LOCALITIES,
            "selection": locality if locality in LOCALITIES else DEFAULT_LOCALITY,
        },
    )


@router.get("/", response_class=HTMLResponse)
def landing(request: Request, locality: str = DEFAULT_LOCALITY) -> HTMLResponse:
    return public_page(request, "home", locality)


@router.get("/for-business", response_class=HTMLResponse)
def for_business(request: Request, locality: str = DEFAULT_LOCALITY) -> HTMLResponse:
    return public_page(request, "business", locality)


@router.get("/for-creators", response_class=HTMLResponse)
def for_creators(request: Request) -> HTMLResponse:
    return public_page(request, "creator", DEFAULT_LOCALITY)


@router.get("/service-worker.js")
def service_worker():
    return FileResponse(
        WEB_DIR / "static" / "service-worker.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache"},
    )
