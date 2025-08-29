from fastapi.middleware.cors import CORSMiddleware
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import cast, String
import threading
import pickle
import socket
import uvicorn
import json
import random
from app.core.node import current_worker, workers, lock, workers_lock
from app.schemas.schema_task import ClientHandler, TaskStatus
from app.utils.logs import logger
from app.models.model_task import AutomationClinetRequest
from app.cruds.crud_process import defualt_task_entries

def handle_task(task_data: dict, db:Session):
    global current_worker
    task_id = task_data.get('task_id')  # You can enhance this later

    if not workers:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="No workers available")

    with workers_lock:
        target_addr = list(workers.keys())[current_worker % len(workers)]
        current_worker += 1
        worker_conn = workers[target_addr]

    print(f"[FastAPI] Sending task to worker {target_addr}")
    task_payload = {'task_id': str(task_id), 'data': task_data.get('data')}

    # defulat task tracking table creating
    stats = defualt_task_entries(req_id=task_id, db=db) 
    print(stats)
    try:
        worker_conn = workers.get(target_addr)
        if worker_conn:
            worker_conn['conn'].sendall(pickle.dumps(task_payload))
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail="Failed to send task to worker.")
    
    return {"status": status.HTTP_202_ACCEPTED, "msg": "The task is queued for processing"}

    # Simulate waiting for response (can be improved with callbacks or async queues)
    # result = None
    # try:
    #     result_data = worker_conn.recv(4096)
    #     result = pickle.loads(result_data)
    # except Exception as e:
    #     raise HTTPException(status_code=500, detail=f"Error receiving result from worker: {e}")

    # return {"result": result.get('result', 'No result received')}

# Add the client request data
def new_client_request(data: ClientHandler, db:Session):
    try:        
        if data.projectID == None or data.userID == None or data.tile == None or data.tile_data == {}:
            return HTTPException(status_code=422, detail=f"Sending request data is invalid!")

        new_request = AutomationClinetRequest(
            tile=data.tile,
            proj_id=data.projectID,
            user_id=data.userID,
            aoi_geojson=data.tile_data,
            desc=f"Processing Tile {data.tile}",
            priority=1
        )        
        db.add(new_request)
        db.commit()
        db.refresh(new_request)
        logger.info(f"New request added.")                
        return new_request
    except Exception as e:
        return e

# Update the worker id in current client request
def update_worker_in_client(id: str, worker_id: str, db:Session):
    try:
        query = db.query(AutomationClinetRequest).filter(AutomationClinetRequest.req_id == id).first()
        logger.info(f"Updating the client request  {query}")
        return True
    except Exception as e:
        logger.error(f"Error: {e}")
        return False
    
# read the current task status
def get_current_task_status(project_id: str, tile: str, db:Session):
    try:
        data = db.query(AutomationClinetRequest).filter(
            AutomationClinetRequest.proj_id == project_id 
            ,AutomationClinetRequest.tile == tile).first()
        logger.info(f"Data: {data}")
        if data:
            result = {'tile': tile, 'project_id': project_id, 'status': data.status, 'request_id': data.req_id}
            return result
        else:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="As per your tile request is not exist.")
    except Exception as e:
        raise e

# checking the request is already exist
def read_duplicate_request(project_id: str, tile: str, db: Session):
    try:
        data = db.query(AutomationClinetRequest).filter(
            AutomationClinetRequest.proj_id == str(project_id),  
            AutomationClinetRequest.tile == tile).first()
        logger.info(f"Duplicate Checking: {data}")
        if data:
            return True, data.status
        else:
            return False, None
    except Exception as e:
        return e

def get_project_details(project_id: str, user_id: str, db: Session):
    try:
        data = db.query(AutomationClinetRequest).filter(AutomationClinetRequest.proj_id == project_id)
        if data:
            projects = db.query(AutomationClinetRequest).filter(AutomationClinetRequest.proj_id == project_id, AutomationClinetRequest.user_id == user_id).all()
            return projects
        else:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Currently for project tiles request are not found. contact to administrator.")    
       
    except Exception as e:
        return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error : {e}")
    
def now_delete_task(req_id: str, db:Session):
    try:
        if not req_id:
            return HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, 
                detail="Request ID is misiing."
            )
        # Query a task
        task = db.query(AutomationClinetRequest).filter(AutomationClinetRequest.req_id==req_id).first()
        if not task:
            return HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task not found."
            )
        db.delete(task)
        db.commit()
        return HTTPException(status_code=status.HTTP_200_OK, detail="Task deleted successfully.")            
    except Exception as e:
        return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error : { str(e)}")
