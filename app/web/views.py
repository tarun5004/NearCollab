from fastapi.templating import Jinja2Templates

from app.settings import SUPPORT_EMAIL, WEB_DIR

templates = Jinja2Templates(directory=WEB_DIR / "templates")
templates.env.globals["support_email"] = SUPPORT_EMAIL
