from mangum import Mangum

from app.features.notifications.application import dispatch_pending
from app.main import app

asgi_handler = Mangum(app)


def handler(event, context):
    if event.get("source") == "aws.events" and event.get("detail-type") == "Scheduled Event":
        return {"delivered": dispatch_pending(limit=4)}
    return asgi_handler(event, context)
