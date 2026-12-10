from fastapi.templating import Jinja2Templates

from app.settings import WEB_DIR

templates = Jinja2Templates(directory=WEB_DIR / "templates")
