from sqlalchemy import Column, String, Integer, ForeignKey, func, DateTime, func, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import JSON, UUID
from enum import Enum
import uuid
from sqlalchemy.sql import func
from app.core.database import Base



# Define possible statuses as enum for safety
class ExecutionStatus(str, Enum):
    none = "None"
    pending = "pending"
    processing = "processing"
    completed = "completed"
    error = "error"

class WorkerStatus(str, Enum):
    offline = "offline"
    idle = "idle"
    processing = "processing"
    error = "error"


# Request client task report table
class AutomationClinetRequest(Base):
    __tablename__ = 'automation_client_requests'
    __table_args__ = {'extend_existing': True}

    req_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tile = Column(String(255), nullable=False)
    proj_id = Column(String(100), nullable=False)
    user_id = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False, default='pending')
    desc = Column(String)  # Same as TEXT in PostgreSQL
    priority = Column(Integer, default=1)
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())
    aoi_geojson = Column(JSON)  # Use JSONB if supported

# Data Processing status report table
class AutomationTaskHandler(Base):
    __tablename__ = 'automation_task_handler'
    __table_args__ = {'extend_existing': True}

    task_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id = Column(UUID(as_uuid=True), nullable=False)
    step = Column(Integer, nullable=False)
    task_name = Column(String(150), nullable=False)
    task_type = Column(String(100))
    execuation_status = Column(SQLEnum(ExecutionStatus), default=ExecutionStatus.pending, nullable=False)
    started_at = Column(DateTime(timezone=True))
    ended_at = Column(DateTime(timezone=True))
    attempt_number = Column(Integer, default=1)
    worker_id = Column(String(100))
    created_at = Column(DateTime(timezone=True), default=func.now())

# Worker Status Report table
class WorkerStatusReport(Base):
    __tablename__ = "worker_status_reports"
    __table_args__ = {'extend_existing': True}

    node_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    worker_id = Column(String(100), nullable=False)
    status = Column(SQLEnum(WorkerStatus), default=WorkerStatus.idle, nullable=False)
    current_task_id = Column(UUID(as_uuid=True), nullable=False)
    ip_address = Column(String(100), nullable=True)
    port = Column(Integer, nullable=True)
    last_error_message = Column(String, nullable=True)
    updated_at =Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

