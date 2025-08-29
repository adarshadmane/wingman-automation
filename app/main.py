# main.py
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import threading
import pickle
import socket
import uvicorn
import random
from app.api.main import api_router
from app.core.node import start_server

app = FastAPI(title="wingman Automation", summary="wingman automation server", version="1.0.1")

# Middleware (for dev only)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

@app.on_event("startup")
def startup_event():
    threading.Thread(target=start_server, daemon=True).start()
# workers = {}
# lock = threading.Lock()
# current_worker = 0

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
#             # 🔁 Read the first message as worker_id
#             worker_id = conn.recv(1024).decode()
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
#             print(f"[Worker Handler] Received result from worker {addr}: {result}")

#     except Exception as e:
#         print(f"[Worker Handler] Connection lost with worker {addr}: {e}")
#     finally:
#         with lock:
#             del workers[addr]
#         conn.close()

# @app.post("/task")
# async def handle_task(task_data: dict):
#     global current_worker
#     task_id = random.randint(0, 100)  # You can enhance this later

#     if not workers:
#         raise HTTPException(status_code=503, detail="No workers available")

#     with lock:
#         target_addr = list(workers.keys())[current_worker % len(workers)]
#         current_worker += 1
#         worker_conn = workers[target_addr]

#     print(f"[FastAPI] Sending task to worker {target_addr}")
#     task_payload = {'id': task_id, 'data': task_data.get('input')}
#     try:
#         worker_conn.send(pickle.dumps(task_payload))
#     except Exception as e:
#         print(e)
#         raise HTTPException(status_code=500, detail="Failed to send task to worker.")
    
#     return {"task_id": task_id, "status": "Task assigned to worker"}

    # Simulate waiting for response (can be improved with callbacks or async queues)
    # result = None
    # try:
    #     result_data = worker_conn.recv(4096)
    #     result = pickle.loads(result_data)
    # except Exception as e:
    #     raise HTTPException(status_code=500, detail=f"Error receiving result from worker: {e}")

    # return {"result": result.get('result', 'No result received')}

# Run worker registration in a background thread
# threading.Thread(target=register_worker, daemon=True).start()

# include router
app.include_router(api_router, prefix="/api/v1")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=7002)