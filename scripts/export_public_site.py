"""Build the public NearCollab pages for a static host."""

import argparse
import json
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from starlette.requests import Request

from app.localities import DEFAULT_LOCALITY, LOCALITIES
from app.main import app
from app.settings import APP_NAME, WEB_DIR
from app.web.views import templates


PAGES = {
    "/": ("home", "index.html"),
    "/for-business": ("business", "for-business/index.html"),
    "/for-creators": ("creator", "for-creators/index.html"),
}


def https_origin(value: str) -> str:
    try:
        parsed = urlsplit(value)
        port = parsed.port
        if (
            parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment
            or any(char.isspace() or char in "\\\x00" for char in value)
        ):
            raise ValueError
    except ValueError:
        raise argparse.ArgumentTypeError("Use the backend HTTPS origin without a path or credentials.") from None
    host = f"[{parsed.hostname}]" if ":" in parsed.hostname else parsed.hostname
    return f"https://{host}" + (f":{port}" if port and port != 443 else "")


def export(output: Path, backend_origin: str) -> None:
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("Choose an empty directory for the static export.")

    shutil.copytree(WEB_DIR / "static", output / "static")
    for path, (page, filename) in PAGES.items():
        request = Request({
            "type": "http", "method": "GET", "path": path, "scheme": "https",
            "headers": [], "query_string": b"", "router": app.router,
        })
        response = templates.TemplateResponse(
            request, "landing.html" if page == "home" else "role-entry.html",
            {
                "app_name": APP_NAME, "page": page, "preview_enabled": False,
                "localities": LOCALITIES, "selection": DEFAULT_LOCALITY,
                "backend_origin": backend_origin,
            },
        )
        destination = output / filename
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(response.body)

    routes = [
        {"route": alias, "rewrite": f"/{filename}", "headers": {"Cache-Control": "public, max-age=300"}}
        for path, (_, filename) in PAGES.items() if path != "/"
        for alias in (path, path + "/")
    ]
    routes.append({"route": "/static/*", "headers": {"Cache-Control": "public, max-age=86400"}})
    configuration = {
        "routes": routes,
        "globalHeaders": {
            "Cache-Control": "public, max-age=300",
            "X-Content-Type-Options": "nosniff",
        },
    }
    (output / "staticwebapp.config.json").write_text(json.dumps(configuration, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-origin", type=https_origin, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    try:
        export(options.output, options.backend_origin)
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
