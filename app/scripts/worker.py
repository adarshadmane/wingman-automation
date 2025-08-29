import socket
import pickle
import time
import json
import os

def start_worker(worker_id, server_ip="172.22.22.154", port=7002):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.connect((server_ip, port))
        print(f"[Worker {worker_id}] Connected to server")

        # send the worker id to server
        sock.sendall(str(worker_id).encode())
        task_id = None
        while True:
            task = sock.recv(4096)
            if not task:
                break

            try:
                data = pickle.loads(task)
                task_id = data.get("id")
                request_data = data.get('data')
                print(f"[Worker {worker_id}] Executing task {task_id}: {request_data}")

                # # Parse request data
                # request_dict = json.loads(request_data)
                # tile_name = request_dict.get("tile_info")
                # geojson_data = request_dict.get("geojson")

                # if not tile_name or geojson_data is None:
                #     raise ValueError("Missing 'tile_info' or 'geojson' in request data")

                # # 1. Dynamically get the user's Documents directory
                # documents_dir = os.path.expanduser("~/Documents")
                # tile_folder = os.path.join(documents_dir, tile_name)

                # # 2. Create folder if it doesn't exist
                # os.makedirs(tile_folder, exist_ok=True)

                # # 3. Write GeoJSON file
                # geojson_path = os.path.join(tile_folder, "Tile.geojson")
                # with open(geojson_path, 'w') as f:
                #     json.dump(json.loads(geojson_data), f, indent=2)

                # print(f"[Worker {worker_id}] GeoJSON saved at: {geojson_path}")
                result = "GeoJSON file created successfully"

            except Exception as e:
                result = f"Error: {e}"

            # Send response back to server
            if task_id is not None:
                response = pickle.dumps({'id': task_id, 'result': result})
            else:
                response = pickle.dumps({'id': 'unknown', 'result': result})
            time.sleep(5)  # Simulate processing delay
            sock.sendall(response)

# Start the worker
# change the worker id as per system
start_worker(worker_id="NPC002") 