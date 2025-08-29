from typing import Union
from fastapi import Depends, APIRouter, HTTPException, status
from app.cruds.crud_task import handle_task
import time
from app.schemas.schema_task import ClientHandler, TaskStatus
from app.utils.logs import logger
from app.cruds.crud_task import new_client_request, get_current_task_status, read_duplicate_request, get_project_details, now_delete_task
from app.core.database import get_db
from sqlalchemy.orm import Session
from app.core.node import current_worker, workers, lock

router = APIRouter(prefix="/task", tags=['Task Handler'])

@router.post("/assigned/")
async def assigned_task():
    logger.info("Task Assigning...")
    status = handle_task(task_data={"bool":True, "status":200})
    print(status)
    time.sleep(5)
    return HTTPException(status_code=200, detail="Task assigned to worker.")

# read request data from clinet machine
@router.post("/send/")
async def handle_client_request(data: ClientHandler, db:Session = Depends(get_db)):
    try:

        is_exist, task_stats = read_duplicate_request(project_id=data.projectID, tile=data.tile, db=db)
        if is_exist:
            return HTTPException(status_code=status.HTTP_208_ALREADY_REPORTED, detail=f"Tile request ID {data.tile} already exists and is currently {task_stats}.")
        else:
            if not workers:
                raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="No workers available")
            
            logger.info(f"fetching client request : {data.tile}")
            result = new_client_request(data=data, db=db)
            
            # fetch current clinet id
            task = {'task_id': result.req_id, 'data': result.aoi_geojson}
            server_status = handle_task(task_data=task, db=db)

            return server_status
    except Exception as e:
        logger.info(f"Error : {e}")
        return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error : {e}")


@router.get("/read_task_status/")
async def read_task_status(project_id:str, tile: str, db:Session =Depends(get_db)):
    try:
        logger.info("Reading task status by using project id and tile")
        result = get_current_task_status(project_id=project_id, tile=tile, db=db)
        return result
    except Exception as e:
        logger.info(f"Error : {e}")
        if e.status_code == 404:
            return e
        return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error :{e}")
    
@router.post("/read_project_tiles_report/")
async def read_project_tiles_report(project_id: str, user_id: str, db:Session=Depends(get_db)):
    try:
        logger.info("Reading tiles summries...")
        data = get_project_details(project_id=project_id, user_id=user_id, db=db)
        return data
    except Exception as e:
        return e
    
@router.delete("/delete_task/")
async def delete_task(req_id: str, db:Session =Depends(get_db)):
    try:
        data = now_delete_task(req_id=req_id, db=db)
        return data
    except Exception as e:
        return e