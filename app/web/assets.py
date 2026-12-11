from pathlib import PurePosixPath

from fastapi.staticfiles import StaticFiles

MEDIA_SUFFIXES = {".avif", ".ico", ".jpeg", ".jpg", ".png", ".webp", ".woff2"}


class PublicAssets(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if response.status_code in {200, 206, 304}:
            suffix = PurePosixPath(path).suffix
            max_age = 86400 if suffix in MEDIA_SUFFIXES else 300
            response.headers["Cache-Control"] = f"public, max-age={max_age}"
        return response
