from pydantic import BaseModel, EmailStr, UUID4, FilePath
from typing import Optional, List, Dict
from datetime import date

class GeoJSON(BaseModel):
    type: str
    crs: Dict | None
    features: List

class ClientHandler(BaseModel):
    tile: str
    userID: UUID4
    projectID: UUID4
    tile_data: Dict

class TaskStatus(BaseModel):
    tile: str
    project_id: UUID4
    status: str

