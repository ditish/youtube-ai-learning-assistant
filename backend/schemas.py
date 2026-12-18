"""FastAPI request schemas."""
from pydantic import BaseModel

class LoadReq(BaseModel):
    video: str

class AskReq(BaseModel):
    video_id: str
    question: str
    search_query: str | None = None

class GeneratePDFReq(BaseModel):
    video_id: str
    notes: str
class MomentSelection(BaseModel):
    id: int
    title: str
    description: str

class ValidateMomentsReq(BaseModel):
    video_id: str
    retrieval_id: str
    moments: list[MomentSelection]