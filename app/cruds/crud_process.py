from fastapi.middleware.cors import CORSMiddleware
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import cast, String, UUID
import threading
import pickle
import socket
import uvicorn
import json
import random
from app.core.node import current_worker, workers, lock
from app.schemas.schema_process import TaskStepsUpdate
from app.utils.logs import logger
from app.models.model_task import AutomationClinetRequest, AutomationTaskHandler



# defualt task tracking status will update 
def defualt_task_entries(req_id:str, db:Session):
    try:
        logger.info("Creating defualt structure for task tracking...")

        task_steps = [
            {'title':'Download Required Files', 'step':1},
            {'title':'Project Initialization', 'step':2},
            {'title':'Flight Image Import', 'step':3},
            {'title':'CSV Files Import', 'step':4},
            {'title':'Photo Alignment', 'step':5},
            {'title':'Tie Point Filtering', 'step':6},
            {'title':'Dense Point Cloud Generation', 'step':7},
            {'title':'Removal of Outliers & Low-Confidence Points', 'step':8},
            {'title':'Mesh Generation', 'step':9},
            {'title':'DEM (Digital Elevation Model) Generation', 'step':10},
            {'title':'Orthomosaic Generation', 'step':11},
            {'title':'Exporting DEM and Orthomosaic', 'step':12},
            {'title':'DTM (Digital Terrain Model) Creation & Export', 'step':13},
        ]
        table_obj = [            
            AutomationTaskHandler(
                request_id=req_id,
                task_name=i.get('title'),
                step=i.get('step')
            ) for i in task_steps
        ]

        logger.info(f"tables entry: {table_obj}")
        db.add_all(table_obj)
        db.commit()
        return HTTPException(status_code=status.HTTP_200_OK, detail="New Entry Added")
    except Exception as e:
        return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error : {str(e)}")


def add_new_task_steps(data: TaskStepsUpdate, db:Session):
    try:
        query = AutomationTaskHandler(
            request_id=data.req_id,
            task_name=data.task_name,
            task_type=data.task_type,
            execuation_status=data.execution_status,
            started_at=data.started_at,
            ended_at=data.ended_at,
            worker_id=data.worker_id
        )

        db.add(query)
        db.commit()
        db.refresh(query)

        logger.info(f"New task added with ID: {query.task_id}")
        return query.task_id
    except Exception as e:
        return False
    

def getting_task_list(request_id: str, db:Session):
    try:
        if not request_id:
            return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Request ID {request_id} is not found")
        data = db.query(AutomationTaskHandler).filter(AutomationTaskHandler.request_id == request_id).all()
        return data
    except Exception as e:
        logger.error(f"Error : {str(e)}")
        return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error : {str(e)}")
    
def update_task_step_status(request_id: str, step: int, stats: str, sd: str, ed: str, worker_id: str, db: Session):
    try:
        data = db.query(AutomationTaskHandler).filter(AutomationTaskHandler.request_id == request_id, AutomationTaskHandler.step == step).first()
        data.execuation_status = stats
        data.started_at = sd
        data.ended_at = ed
        data.worker_id = worker_id
        db.commit()
        db.refresh(data)
        return True
    except Exception as e:
        return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error : {str(e)}")
