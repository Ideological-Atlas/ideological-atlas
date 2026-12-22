from typing import Literal

from pydantic import BaseModel

EventName = Literal[
    "home_view",
    "test_started",
    "quick_test_completed",
    "level_completed",
    "discovery_viewed",
    "result_shared",
    "registered",
    "comparison_viewed",
    "entity_viewed",
]


class EventRequest(BaseModel):
    name: EventName
