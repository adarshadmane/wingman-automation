from fastapi.middleware.cors import CORSMiddleware
from fastapi import Depends
from sqlalchemy.orm import Session
import threading
import pickle
import socket
import uvicorn
import random
from app.core.database import get_db
from app.models.model_task import AutomationClinetRequest, ExecutionStatus
from app.utils.logs import logger

db_gen = get_db()
db = next(db_gen) 


workers = None
lock = threading.Lock()
current_worker = 0



# def register_worker():
#     worker_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
#     worker_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
#     worker_socket.bind(("0.0.0.0", 7002))
#     worker_socket.listen(5)
#     print("[FastAPI Server] Listening for workers on port 7002...")

#     while True:
#         conn, addr = worker_socket.accept()
#         print(f"[FastAPI Server] Worker connected: {addr}")

#         try:
#             # Read the first message as worker_id
#             worker_id = conn.recv(16384).decode()
#             if not worker_id:
#                 conn.close()
#                 continue
#         except:
#             print(f"[FastAPI Server] Failed to receive worker ID from {addr}")
#             conn.close()
#             continue

#         global worker_counter
#         with lock:
#             workers[worker_id] = conn  # Now using custom worker_id
#             print(f"[FastAPI Server] Registered worker with ID: {worker_id}")

#         threading.Thread(target=handle_worker, args=(conn, worker_id)).start()

# def handle_worker(conn, addr):
#     try:
#         while True:
#             data = conn.recv(4096)
#             if not data:
#                 break
#             result = pickle.loads(data)
            
#             status = update_task_completion_status(req_id=result.get('task_id'), status=result.get('status'), db=db)
#             print(status)

#             print(f"[Worker Handler] Received result from worker {addr}: {result}")

#     except Exception as e:
#         print(f"[Worker Handler] Connection lost with worker {addr}: {e}")
#     finally:
#         with lock:
#             del workers[addr]
#         conn.close()


# import socket
# import pickle
# import threading
import json
from typing import Dict

# Global registry for connected workers
workers: Dict[str, dict] = {}
workers_lock = threading.Lock()

def handle_worker_connection(conn, addr):
    print(f"[SERVER] Worker connected from {addr}")

    try:
        # Step 1: Expect registration message first
        raw_data = conn.recv(16384)
        if not raw_data:
            print(f"[SERVER] Empty data received from {addr}. Closing.")
            return

        try:
            message = pickle.loads(raw_data)
        except pickle.PickleError as e:
            print(f"[SERVER] Failed to unpickle registration message: {e}")
            return

        if message.get('type') != 'registration':
            print(f"[SERVER] Expected registration message. Got: {message.get('type')}")
            return

        worker_info = message.get('data', {})
        worker_id = worker_info.get('worker_id')

        if not worker_id:
            print("[SERVER] Registration missing 'worker_id'.")
            return

        # Step 2: Register worker
        with workers_lock:
            workers[worker_id] = {
                "conn": conn,
                "info": worker_info,
                "address": addr,
                "status": "idle"
            }
            print(f"[SERVER] Worker {worker_id} registered successfully.")
            print(f"Worker Info:\n{json.dumps(worker_info, indent=2)}")

        # Step 3: Task loop (placeholder for now)
        while True:
            try:
                task_response = conn.recv(65536)
                if not task_response:
                    print(f"[SERVER] Worker {worker_id} disconnected.")
                    break

                try:
                    response = pickle.loads(task_response)
                    print(f"[SERVER] Response from worker {worker_id}: {response}")
                except pickle.PickleError as e:
                    print(f"[SERVER] Error decoding response: {e}")

            except Exception as e:
                print(f"[SERVER] Error receiving data from {worker_id}: {e}")
                break

    finally:
        # Cleanup on disconnect
        with workers_lock:
            if worker_id in workers:
                del workers[worker_id]
                print(f"[SERVER] Worker {worker_id} removed.")

        conn.close()


def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("0.0.0.0", 7002))
    server.listen(10)

    print(f"[SERVER] Listening for workers on 0.0.0.0:7002...")

    while True:
        conn, addr = server.accept()
        thread = threading.Thread(
            target=handle_worker_connection,
            args=(conn, addr),
            daemon=True
        )
        thread.start()


# Update the task steps by client id 
def update_task_completion_status(req_id: str, status:bool, db:Session):
    try:        
        logger.info(f"Updatig worker response from this client_id: {req_id}")
        query = db.query(AutomationClinetRequest).filter(AutomationClinetRequest.req_id == req_id).first()
        logger.info(f"Query : {query}")
        if status:
            query.status = ExecutionStatus.completed
            query.desc = status
        else:
            query.status = ExecutionStatus.error
            query.desc = status
        
        db.commit()
        db.refresh(query)
        return True
    except Exception as e:
        logger.error(f"Error : {e}")
        return False


# Run worker registration in a background thread
# threading.Thread(target=register_worker, daemon=True).start()

    


