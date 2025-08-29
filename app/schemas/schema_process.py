from pydantic import BaseModel, EmailStr, UUID4, FilePath
from typing import Optional, List, Dict
from datetime import date


class TaskStepsUpdate(BaseModel):
    req_id: str
    task_name: str
    task_type: str
    execution_status: str
    started_at: str
    ended_at: str
    worker_id: str

