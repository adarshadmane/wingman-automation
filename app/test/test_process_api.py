import time
import requests
import random
from typing import List

# API URL base and headers
base_url = "http://172.22.38.227:7001/api/v1/process/update_task_steps/"

# Dummy request ID and worker ID
REQUEST_ID = "03da556d-5cf6-4fa9-b5eb-4aacbedd3189"
WORKER_ID = "NPC001"

# List of tasks with step numbers and names
task_steps: List[dict] = [
    {"name": "addPhotos", "step": 1},
    {"name": "matchPhotos", "step": 2},
    {"name": "alignCameras", "step": 3},
    {"name": "buildDem", "step": 4},
    {"name": "buildDepthMaps", "step": 5},
    {"name": "buildPointCloud", "step": 6},
    {"name": "buildModel", "step": 7},
    {"name": "buildOrthomosaic", "step": 8}
]

# Function to send GET request
def send_task_update(task: dict):

    params = {
        "request_id": REQUEST_ID,
        "step": task["step"],
        "stats": "completed",
        "sd": "2024-01-01T10:00:00Z",  # started_at
        "ed": "2024-01-01T10:05:00Z",  # ended_at
        "worker_id": WORKER_ID
    }

    try:
        response = requests.get(base_url, params=params)
        print(f"Sent task: {task['name']}, Status Code: {response.status_code}")
        print("Response:", response.json())
    except Exception as e:
        print(f"Error sending task {task['name']}: {e}")

# Main loop
if __name__ == "__main__":
    idx = 0
    while True:
        task = task_steps[idx % len(task_steps)]
        send_task_update(task)
        idx += 1
        time.sleep(2)  # Wait 5 seconds before next task