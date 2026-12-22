from fastapi import APIRouter, status
from fastapi.responses import Response

from app.repositories import events as events_repo
from app.schemas.events import EventRequest

router = APIRouter(tags=["events"])


@router.post("/api/events/", status_code=status.HTTP_204_NO_CONTENT, operation_id="recordEvent")
def record_event(payload: EventRequest) -> Response:
    """Add one to today's counter of an action. The request leaves no other trace."""
    events_repo.record(payload.name)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
