"""FastAPI request schemas."""
from pydantic import BaseModel

class LoadReq(BaseModel):
    video: str

class AskReq(BaseModel):
    video_id: str
    question: str

class GeneratePDFReq(BaseModel):
    video_id: str
    notes: str
