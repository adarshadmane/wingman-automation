from typing import Union
from fastapi import Depends, APIRouter, HTTPException, status
from app.cruds.crud_task import handle_task
import time
from app.schemas.schema_task import ClientHandler, TaskStatus
from app.schemas.schema_process import TaskStepsUpdate
from app.utils.logs import logger
from app.cruds.crud_task import new_client_request, get_current_task_status, read_duplicate_request, get_project_details, now_delete_task
from app.cruds.crud_process import add_new_task_steps, getting_task_list, update_task_step_status
from app.core.database import get_db
from sqlalchemy.orm import Session


router = APIRouter(prefix="/process", tags=['Process Handler'])

@router.post("/new_task_steps/")
async def new_task_steps(data: TaskStepsUpdate, db:Session=Depends(get_db)):
    try:
        logger.info(f"Updataing... ")
        result = add_new_task_steps(data=data, db=db)
        logger.info("result --> ", result)
        return result
    except Exception as e:
        return e
    
@router.get("/read_task_details_by_id/")
async def read_task_details_by_id(request_id: str, db: Session= Depends(get_db)):
    try:
        result = getting_task_list(request_id=request_id, db=db)
        return result
    except Exception as e:
        logger.error(f"Error : {e}")
        return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error : {str(e)}")
    
@router.get("/update_task_steps/")
async def update_task_steps(request_id: str, step: int, stats: str, sd: str, ed: str, worker_id: str, db: Session=Depends(get_db)):
    result = update_task_step_status(request_id=request_id, step=step, stats=stats, sd=sd, ed=ed, worker_id=worker_id, db=db)
    return HTTPException(status_code=status.HTTP_200_OK, detail="Step update successfully")



