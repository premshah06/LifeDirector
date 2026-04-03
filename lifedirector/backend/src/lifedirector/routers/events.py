"""
GET /events — SSE stream for the current user.
Frontend connects once; receives transcription.complete, narrative.chunk, etc.
"""
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from lifedirector.routers.entries import get_current_user_id
from lifedirector.services.sse import sse_manager

router = APIRouter(tags=["events"])


@router.get("/events")
async def event_stream(
    user_id: int = Depends(get_current_user_id),
) -> StreamingResponse:
    return StreamingResponse(
        sse_manager.stream(user_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # disable Nginx buffering
            "Connection": "keep-alive",
        },
    )
