import Metashape
import os
import json
import csv
import boto3
from botocore.client import Config
import geopandas as gpd
from tempfile import TemporaryDirectory
from pyproj import CRS, Transformer
from pathlib import Path
import argparse
import sys
from shapely.geometry import Point, Polygon, shape
from shapely.ops import transform
from pyproj import Transformer
import requests

RequestID = None

def update_task_step_status(request_id: str, step: int, stats: str, sd: str, ed: str, worker_id: str):
    """
    Update the status of a specific task step in the database.
    
    Args:
        request_id (str): The ID of the request.
        step (int): The step number to update.
        stats (str): The status of the task step.
        sd (str): The start date of the task step.
        ed (str): The end date of the task step.
        worker_id (str): The ID of the worker handling the task.
    
    Returns:
        bool: True if the update was successful, False otherwise.
    """
    # Placeholder for actual database update logic
    print(f"Updating task {request_id}, step {step} to status '{stats}' with worker {worker_id}")
    
    
    return True



# MinIO connection setup
def s3_connection():
    try:
        s3 = boto3.client(
            's3',
            endpoint_url="http://172.22.38.27:6001",
            aws_access_key_id="minioadmin",
            aws_secret_access_key="minioadmin",
            config=Config(signature_version='s3v4'),
            region_name='us-east-1'
        )
        print("MinIO connection successful.")
        return s3
    except Exception as e:
        print(f"Error connecting to MinIO: {e}")
        return None

# global geojson variable
GLOBAL_GEOJSON = None


# Download all required files
def setup_initial_download(geojson):
    
    # Access Minio Connection
    s3_client = s3_connection()
    if not s3_client:
        Metashape.app.messageBox("Failed to connect to MinIO.")
        return


    def fetch_subfolders(bucket, prefix):
        try:
            response = s3_client.list_objects_v2(Bucket=bucket, Prefix=prefix, Delimiter='/')
            return [common_prefix['Prefix'] for common_prefix in response.get('CommonPrefixes', [])]
        except Exception as e:
            print(f"Error listing MinIO folders: {e}")
            return []
    
    def download_from_minio(bucket, prefix, tile_path):
        try:
            # Normalize paths
            prefix = prefix.rstrip('/') + '/'  # Ensure trailing slash
            base_folder_name = os.path.basename(prefix[:-1])  # Last folder name from prefix

            # Local root path where all downloaded content will go
            local_root_path = os.path.join(tile_path, base_folder_name)
            os.makedirs(local_root_path, exist_ok=True)
            print(f"Downloading to base folder: {local_root_path}")

            def recursive_download(current_prefix, local_dir):
                response = s3_client.list_objects_v2(Bucket=bucket, Prefix=current_prefix)

                # Separate files and sub-folders
                files = [obj for obj in response.get('Contents', []) if not obj['Key'].endswith('/')]
                folders = [p['Prefix'] for p in response.get('CommonPrefixes', [])]

                # Download files in current level
                for obj in files:
                    key = obj['Key']
                    rel_path = key[len(prefix):]  # Relative path inside the prefix
                    local_file_path = os.path.join(local_root_path, rel_path)

                    os.makedirs(os.path.dirname(local_file_path), exist_ok=True)
                    print(f"Downloading: {key} -> {local_file_path}")
                    s3_client.download_file(bucket, key, local_file_path)

                # Recursively process subfolders
                for folder in folders:
                    rel_path = folder[len(prefix):]  # Relative folder inside prefix
                    new_local_dir = os.path.join(local_root_path, rel_path)
                    recursive_download(folder, new_local_dir)

            # Start recursive download
            recursive_download(prefix, local_root_path)

            print("Download completed with folder structure preserved.")
            return True

        except Exception as e:
            print(f"Error during MinIO download: {e}")
            return False

    
    # Ensure that folder is exist or not
    def ensure_folder_in_documents(folder_path):
        print("Requested folder path:", folder_path)
        
        # Get user's Documents directory
        documents_dir = os.path.expanduser(r"C:\Users\Aakashe\Documents\22390755")
        
        # Join the requested folder structure with Documents
        full_path = os.path.join(documents_dir, folder_path.replace("/", os.sep))
        
        # Create the directory recursively if it doesn't exist
        try:
            os.makedirs(full_path, exist_ok=True)
            print(f"Folder ensured at: {full_path}")
            return full_path
        except Exception as e:
            print(f"Error creating folder: {e}")
            return None

    # Minio bucket name
    bucket_name = "maps"
    print("Bucket name:", bucket_name)

    # Fetching minio paths
    properties = geojson["features"][0]["properties"]    
    print("Properties fetch successfully....", properties)

    
    raw_data_path = properties["RAWDATA_PATH"]
    print("raw data poath:", raw_data_path)
    csv_data_path = properties["GEOTAG_CSV_PATH"]
    print("csv data poath:", csv_data_path)
    imgery_data_path = properties["IMAGERY_DATA_PATH"]
    imgery_report_path = properties["IMAGERY_REPORT_PATH"]
    project_report_path = properties["PROJECT_PATH"]
    tile_name = f"{properties['REGION']}_{properties['STATE_1']}_{properties['AIRSPACE_1']}_{properties['LOC_ON_MG']}_{properties['CREATED_AT']}"
    tile= f"{properties['LOC_ON_MG']}"
    print("tile name generate:", tile_name)

    result_path = ensure_folder_in_documents(tile_name)    
    print("Result path -->", result_path)
    if not result_path:
        Metashape.app.messageBox(f"Could not find folder '{tile_name}' in Documents.")
        return

    # Download image and CSV data
    image_status = download_from_minio(bucket_name, raw_data_path, result_path)
    print("Image download:", image_status)
    csv_status = download_from_minio(bucket_name, csv_data_path, result_path)
    print("CSV download:", csv_status)
    imagery_data = download_from_minio(bucket_name, imgery_data_path, result_path) 
    imagery_report = download_from_minio(bucket_name, imgery_report_path, result_path) 
    project_report = download_from_minio(bucket_name, project_report_path, result_path) 

    def create_folder_path(base_path, data_path):
        folder_name = data_path.rstrip('/').split('/')[-1]
        print("folder_name --", folder_name)
        physical_path = os.path.join(base_path, folder_name).replace("\\", "/")
        return physical_path

    # Build physical paths
    if result_path.endswith(tile_name):
        print("Root folder is exist...")
        physical_csv_path = create_folder_path(result_path, csv_data_path)
        physical_raw_path = create_folder_path(result_path, raw_data_path)
        physical_img_data_path = create_folder_path(result_path, imgery_data_path)
        physical_img_report_path = create_folder_path(result_path, imgery_report_path)
        physical_project_path = create_folder_path(result_path, project_report_path)
    else:
        print(f"The root folder {tile_name} is not created yet.")
        return None
    
    # Update GeoJSON properties
    geojson['features'][0]['properties']['physical_root_path'] = os.path.join(result_path, "").replace("\\", "/")
    geojson['features'][0]['properties']['physical_raw_path'] = physical_raw_path
    geojson['features'][0]['properties']['physical_csv_path'] = physical_csv_path
    geojson['features'][0]['properties']['physical_img_data_path'] = physical_img_data_path
    geojson['features'][0]['properties']['physical_img_report_path'] = physical_img_report_path
    geojson['features'][0]['properties']['physical_project_path'] = physical_project_path

    # Save updated GeoJSON
    GLOBAL_GEOJSON = geojson  # assuming this is the modified geojson dict
    print("gloabal -->",GLOBAL_GEOJSON)

    geojson_save_path = os.path.join(result_path, "Tile_Param.geojson")

    try:
        with open(geojson_save_path, 'w') as f:
            json.dump(GLOBAL_GEOJSON, f, indent=2)
        print(f"GeoJSON saved at: {geojson_save_path}")
    except Exception as e:
        print(f"Error saving GeoJSON: {e}")

    print("Process completed successfully.")
    # Metashape.app.messageBox("Project setup complete. Check logs for details.")
    return GLOBAL_GEOJSON

# Create a project
def create_project_from_json(geojson):
    # Path to the JSON file
    data = geojson  # Replace with the actual path to your JSON file
    print(data)
    
    # Extract relevant information from JSON
    properties = data["features"][0]['properties']  # Get the first feature in the features array
    tile_name = f"{properties['REGION']}_{properties['STATE_1']}_{properties['AIRSPACE_1']}_{properties['LOC_ON_MG']}_{properties['CREATED_AT']}"  # Access Tile_Name directly from the feature
    tile_data_path = properties["physical_project_path"]  # Access tile_data_path inside properties
    project_folder_path = properties["physical_project_path"]
    print("project folder --->", project_folder_path)
    
    # Define the project file path
    project_file_path = os.path.join(project_folder_path, f"{tile_name}.psx")

    # Create a new Metashape project
    doc = Metashape.app.document
    doc.save(project_file_path)

    # Save the project
    doc.save()
    print("Project Saved...")

    # print("Updating Geojson...")
    # data["features"][0]["properties"]["physical_project_path"] = project_file_path
    
    # try:    
    #     with open(json_path, 'w') as f:
    #         f.write(json.dumps(data, indent=2))
    # except Exception as e:
    #     print(e)

    print("Project File Path Added...")

    print(f"Project '{tile_name}' created and saved at: {project_file_path}")

# Import images
def import_images_from_folders(geojson):
    # Path to the JSON file
    # json_path = geojson  # Replace with the actual path to your JSON file

    # # Load JSON data
    # with open(json_path, 'r') as file:
    #     data = json.load(file)

    # Extract relevant information from JSON
    properties = geojson["features"][0]["properties"]  # Get the first feature in the features array
    tile_name = f"{properties['REGION']}_{properties['STATE_1']}_{properties['AIRSPACE_1']}_{properties['LOC_ON_MG']}_{properties['CREATED_AT']}"  # Access Tile_Name directly from the feature
    # project_name = feature["properties"]["U1"]  # Access U1 inside properties
    project_path = properties["physical_project_path"]  # Access tile_data_path inside properties
    raw_data_path = properties["physical_raw_path"]  # Access raw_data_path inside properties
    num_of_folder_paths = properties["NOFP"]  # Number of folders to process

    # Create a new folder for the project
    project_folder = os.path.join(project_path)
    os.makedirs(project_folder, exist_ok=True)

    print("Project Path --> ", project_folder)

    # Define the project file path
    project_file_path = os.path.join(project_path, f"{tile_name}.psx")

    # Create or open a Metashape project
    doc = Metashape.app.document
    if not doc.path:
        doc.save(project_file_path)
    else:
        doc.open(project_file_path)
   

    # Get all subfolders in raw_data_path
    subfolders = [os.path.join(raw_data_path, name) for name in os.listdir(raw_data_path)
                  if os.path.isdir(os.path.join(raw_data_path, name))]
    
    # Ensure we only process the specified number of folders
    subfolders = subfolders[:num_of_folder_paths]

    # Import images from each folder into a separate chunk
    for folder in subfolders:
        # Use the folder name as the chunk name
        folder_name = os.path.basename(folder)  # Extract the folder name

        # Add a new chunk
        chunk = doc.addChunk()
        chunk.label = folder_name  # Set the chunk label to the folder name

        # Get all image files in the folder
        image_files = [os.path.join(folder, file) for file in os.listdir(folder)
                       if file.lower().endswith(('.jpg', '.jpeg', '.png', '.tif', '.tiff'))]

        # Add photos to the chunk
        chunk.addPhotos(image_files,progress=progress_print)

        print(f"Imported {len(image_files)} images from folder '{folder_name}' into chunk '{chunk.label}'.")

    # Save the project
    doc.save()
    print(f"Project '{tile_name}' created and saved at: {project_file_path}")

# Import CSV
def import_csv_and_merge_chunks(geojson):
    # # Path to the JSON file
    # json_path = r"C:\Users\TechAakashe\Documents\MasterPC\W_MH_G_22340753_120624\Tile_param.geojson"  # Replace with the actual path to your JSON file

    # # Load JSON data
    # with open(json_path, 'r') as file:
    #     data = json.load(file)

    # Extract relevant information from JSON
    properties = geojson["features"][0]["properties"]  # Get the first feature in the features array
    tile_name = f"{properties['REGION']}_{properties['STATE_1']}_{properties['AIRSPACE_1']}_{properties['LOC_ON_MG']}_{properties['CREATED_AT']}"  # Access Tile_Name directly from the feature
    # project_name = properties["U1"]  # Access U1 inside properties
    project_path = properties["physical_project_path"]
    tile_data_path = properties["physical_root_path"]  # Access tile_data_path inside properties
    raw_data_path = properties["physical_raw_path"]  # Access raw_data_path inside properties
    geotagged_csv_path = properties["physical_csv_path"]  # Path to geotagged CSVs
    num_of_folder_paths = properties["NOGC"]  # Number of folders to process

    # Create a new folder for the project
    project_folder = os.path.join(project_path)
    os.makedirs(project_folder, exist_ok=True)

    print("Project Path --> ", project_folder)

    # Define the project file path
    project_file_path = os.path.join(project_path, f"{tile_name}.psx")

    # Open or create a Metashape project
    doc = Metashape.app.document
    if not doc.path:
        doc.save(project_file_path)
    else:
        doc.open(project_file_path)

    # Set the coordinate reference system (CRS) for all chunks to WGS 84 (EPSG::4326)
    crs = Metashape.CoordinateSystem("EPSG::4326")  # WGS 84

    # Get all subfolders in raw_data_path and geotagged_csv_path
    raw_subfolders = [os.path.join(raw_data_path, name) for name in os.listdir(raw_data_path)
                      if os.path.isdir(os.path.join(raw_data_path, name))]
    csv_subfolders = [os.path.join(geotagged_csv_path, name) for name in os.listdir(geotagged_csv_path)
                      if os.path.isdir(os.path.join(geotagged_csv_path, name))]

    # Ensure we only process the specified number of folders
    raw_subfolders = raw_subfolders[:num_of_folder_paths]
    csv_subfolders = csv_subfolders[:num_of_folder_paths]

    # Import CSV files for each chunk
    for folder in raw_subfolders:
        folder_name = os.path.basename(folder)  # Extract the folder name
        chunk = next((c for c in doc.chunks if c.label == folder_name), None)  # Find the chunk by folder name

        if chunk is None:
            print(f"No chunk found with name '{folder_name}'. Skipping...")
            continue

        # Set the CRS for the chunk
        chunk.crs = crs
        print(f"Set CRS for chunk '{chunk.label}' to WGS 84 (EPSG::4326).")

        # Set camera location accuracy to 0.01 meters
        chunk.camera_location_accuracy = Metashape.Vector([0.01, 0.01, 0.01])
        print(f"Set camera location accuracy for chunk '{chunk.label}' to 0.01 meters.")

        # Find the corresponding CSV folder
        csv_folder = next((f for f in csv_subfolders if os.path.basename(f) == folder_name), None)
        if csv_folder is None:
            print(f"No CSV folder found for '{folder_name}'. Skipping...")
            continue

        # Find all CSV files in the folder
        csv_files = [os.path.join(csv_folder, file) for file in os.listdir(csv_folder)
                     if file.lower().endswith('.csv')]

        for csv_file in csv_files:
            try:
                # Ensure forward slashes are used in the file path
                csv_file = csv_file.replace("\\", "/")
                print(f"Importing CSV file: {csv_file}")

                # Import the entire CSV file using chunk.importReference()
                chunk.importReference(
                    path=csv_file,
                    format=Metashape.ReferenceFormatCSV,
                    columns="nyxz",  # Adjusted for latitude, longitude order in the CSV file
                    delimiter="\t",  # Assuming tab-delimited CSV; change if necessary
                    skip_rows=0,  # Skip no rows by default
                    create_markers=True  # Create markers for missing entries
                )

                print(f"Successfully imported reference data from CSV file: {csv_file}")

            except Exception as e:
                print(f"Error importing CSV file {csv_file}: {e}")
                continue

        print(f"Imported CSV data into chunk '{chunk.label}'.")

    # Merge all chunks into a single chunk named "merged"
    print("Merging chunks...")
    if len(doc.chunks) == 0:
        print("No chunks available to merge. Exiting...")
        return

    print(f"Number of chunks to merge: {len(doc.chunks)}")
    merged_chunk = doc.mergeChunks(progress=progress_print)

    # Save the project immediately after merging
    doc.save()
    print(f"Project saved at: {project_file_path}")

    # Reload the project to ensure the merged chunk is recognized
    doc.open(project_file_path)
    print(f"Project reloaded from: {project_file_path}")

    # Verify if the merged chunk exists
    merged_chunk = next((c for c in doc.chunks if c.label == "Merged Chunk"), None)
    if merged_chunk is None:
        print("Failed to merge chunks. Exiting...")
        return

    print(f"Merged chunks into a single chunk named '{merged_chunk.label}'.")

    # Set the CRS for the merged chunk
    merged_chunk.crs = crs
    print(f"Set CRS for merged chunk '{merged_chunk.label}' to WGS 84 (EPSG::4326).")

    # Set camera location accuracy to 0.01 meters for the merged chunk
    merged_chunk.camera_location_accuracy = Metashape.Vector([0.01, 0.01, 0.01])
    print(f"Set camera location accuracy for merged chunk '{merged_chunk.label}' to 0.01 meters.")

    # Update the transformation for the merged chunk
    merged_chunk.updateTransform()
    print(f"Updated transformation for merged chunk '{merged_chunk.label}'.")

    # Save the project again after setting CRS and accuracy
    doc.save()
    print(f"Project saved at: {project_file_path}")

# Progress callback function
def progress_print(progress, task_name="Processing"):
    percent = progress
    print(f"{task_name}: {percent:.2f}% completed")
    return True  # Return True to continue processing

# Align Images
def align_process(geojson, removed_count):
    # Paths to JSON files
    # tile_params_path = r"C:\Users\TechAakashe\Documents\MasterPC\W_MH_G_22340753_120624\Tile_param.geojson"
    processing_params_path = r"C:\Program Files\Agisoft\Metashape Pro\wingman\settings\Processing_params.json"

    # Load JSON data
    try:
        with open(processing_params_path, 'r') as file:
            processing_params = json.load(file)
    except Exception as e:
        print(f"Error loading Processing_params.json: {e}")
        exit()

    # Extract photogrammetry parameters from the JSON
    align_photos_params = processing_params.get("align_photos", {})
    if not align_photos_params:
        print("No 'align_photos' parameters found in Processing_params.json. Exiting...")
        exit()

    # Extract relevant parameters for Align Photos task
    downscale = align_photos_params.get("downscale", 1)  # Default: High (1)
    generic_preselection = align_photos_params.get("generic_preselection", True)
    keypoint_limit = align_photos_params.get("keypoint_limit", 40000)
    tiepoint_limit = align_photos_params.get("tiepoint_limit", 4000)
    max_image_align_threshold = (align_photos_params.get("max_image_align_threshold", 5)) + removed_count  # Default: Allow up to 5 unaligned images

    # Open the Metashape project
    doc = Metashape.app.document

    # Select the chunk named "Merged Chunk"
    merged_chunk = next((chunk for chunk in doc.chunks if chunk.label == "Merged Chunk"), None)
    if merged_chunk is None:
        print("No chunk named 'Merged Chunk' found. Exiting...")
        return

    print(f"Selected chunk: {merged_chunk.label}")

    # Align photos using matchPhotos()
    print("Aligning photos using matchPhotos()...")
    try:
        merged_chunk.matchPhotos(
            downscale=downscale,
            generic_preselection=generic_preselection,
            keypoint_limit=keypoint_limit,
            tiepoint_limit=tiepoint_limit,
            filter_mask=False,  # Optional, not specified in JSON
            mask_tiepoints=True,  # Optional, not specified in JSON
            filter_stationary_points=True,  # Optional, not specified in JSON
            keep_keypoints=False,  # Optional, not specified in JSON
            progress=progress_print(**, task_name="Align Images")

        )
        print("Photos matched successfully.")
    except Exception as e:
        print(f"Error during photo matching: {e}")
        return

    # Align cameras after matching photos
    try:
        merged_chunk.alignCameras(progress=progress_print)
        print("Cameras aligned successfully.")
    except Exception as e:
        print(f"Error during camera alignment: {e}")
        return

    # Check if all images are aligned
    unaligned_images = [camera for camera in merged_chunk.cameras if not camera.transform]
    total_images = len(merged_chunk.cameras)
    unaligned_count = len(unaligned_images)

    print(f"Total images: {total_images}, Unaligned images: {unaligned_count}")

    if unaligned_count > max_image_align_threshold:
        print(f"Too many unaligned images ({unaligned_count}). Exiting...")
        return
    else:
        print(f"Alignment check passed. Proceeding with {unaligned_count} unaligned images (threshold: {max_image_align_threshold}).")

    # Save the project
    try:
        doc.save()
        print(f"Project saved ")
    except Exception as e:
        print(f"Error saving project: {e}")
        return

# Mark GCPs
def mark_gcp(geojson):
    # Assume these variables are defined in the scope or retrieved somehow
    gcp_present = geojson.get("gcp_present", False)
    gcp_updated = geojson.get("gcp_updated", False)

    if gcp_present:
        if gcp_updated:
            # Both GCP present and updated, continue
            print("GCP is present and already updated.")
            return True  # Or perform some action
        else:
            # GCP present but not updated, break (stop further processing)
            print("GCP is present but not updated. Stopping.")
            return False  # Or raise an exception depending on your use case
    else:
        # GCP not present, continue
        print("GCP is not present. Continuing.")
        return True  # Proceed with other logic
    
# Tie point filtering
def filter_tie_points_and_clean(geojson):
    # Paths to JSON files
    processing_params_path = r"C:\Program Files\Agisoft\Metashape Pro\wingman\settings\Processing_params.json"

    tile_params = geojson

    try:
        with open(processing_params_path, 'r') as file:
            processing_params = json.load(file)
    except Exception as e:
        print(f"Error loading Processing_params.json: {e}")
        return

    # Path to the Metashape project
    project_file_path = tile_params["features"][0]["properties"]["physical_project_path"]
    output_csv_dir = os.path.dirname(project_file_path)

    # Open the Metashape project
    doc = Metashape.app.document
    
    # Select the chunk named "Merged Chunk"
    merged_chunk = next((chunk for chunk in doc.chunks if chunk.label == "Merged Chunk"), None)
    if merged_chunk is None:
        print("No chunk named 'Merged Chunk' found. Exiting...")
        return
    print(f"Selected chunk: {merged_chunk.label}")

    # Step 1: Duplicate the chunk
    print("Duplicating chunk...")
    duplicated_chunk = merged_chunk.copy()
    duplicated_chunk.label = "Filtered_Chunk"
    print(f"Created duplicate chunk: {duplicated_chunk.label}")

    # Step 2: Save the project
    try:
        doc.save()
        print(f"Project saved at: {project_file_path}")
    except Exception as e:
        print(f"Error saving project: {e}")
        return
   
    # Filter Tie Points - Projection Accuracy
    reconstruction_uncertainty_params = processing_params.get("reconstruction_uncertainty", {})
    target_value = reconstruction_uncertainty_params.get("target_value", 8)
    max_iterations = reconstruction_uncertainty_params.get("max_iterations", 5)
    tolerance_range = reconstruction_uncertainty_params.get("tolerance_limit", 10)
    reduction_ratio = reconstruction_uncertainty_params.get("reduction_ratio", 0.2)
    threshold_percent = reconstruction_uncertainty_params.get("threshold_percent", 15)
    print("Applying gradual selection for Reconstruction Uncertainty...")
    apply_gradual_selection_and_optimize(
        chunk=duplicated_chunk,
        criterion=Metashape.TiePoints.Filter.ReconstructionUncertainty,
        target_value=target_value,
        max_iterations=max_iterations,
        tolerance_range=tolerance_range,
        threshold_percent=threshold_percent,
        reduction_ratio=reduction_ratio,
        camera_optimize_params=processing_params.get("camera_optimize", {}),  # Pass camera optimization params
        doc=doc,  # Pass the document object
        output_dir=output_csv_dir
    )

    # Filter Tie Points - Projection Accuracy
    projection_accuracy_params = processing_params.get("projection_accuracy", {})
    target_value = projection_accuracy_params.get("target_value", 2)
    max_iterations = projection_accuracy_params.get("max_iterations", 10)
    tolerance_range = projection_accuracy_params.get("tolerance_limit", 3)
    reduction_ratio = projection_accuracy_params.get("reduction_ratio", 0.1)
    threshold_percent = projection_accuracy_params.get("threshold_percent", 15)

    print("Applying gradual selection for Projection Accuracy...")
    apply_gradual_selection_and_optimize(
        chunk=duplicated_chunk,
        criterion=Metashape.TiePoints.Filter.ProjectionAccuracy,
        target_value=target_value,
        max_iterations=max_iterations,
        tolerance_range=tolerance_range,
        threshold_percent=threshold_percent,
        reduction_ratio=reduction_ratio,
        camera_optimize_params=processing_params.get("camera_optimize", {}),  # Pass camera optimization params
        doc=doc,  # Pass the document object
        output_dir=output_csv_dir
    )

    # Save the project after processing
    try:
        doc.save()
        print("Project saved successfully.")
    except Exception as e:
        print(f"Error saving project: {e}")

# Apply apply gradual selection and optimize Cameras
def apply_gradual_selection_and_optimize(chunk, criterion, target_value, max_iterations, tolerance_range, threshold_percent, reduction_ratio, camera_optimize_params, doc, output_dir):

    for i in range(max_iterations):
        print(f"Iteration {i + 1}/{max_iterations} for criterion: {criterion}")
        # Recalculate total points
        total_points = len(chunk.tie_points.points)
        if total_points == 0:
            print("No more tie points left. Stopping.")
            break
        print(f"Total points remaining: {total_points}")

        # Initialize the filter to get the current level
        filter = Metashape.TiePoints.Filter()
        filter.init(chunk, criterion=criterion)

        # Fetch the current level (maximum value of the criterion)
        current_level = filter.max_value
        current_level=round(current_level)
        print(f"Current level: {current_level}, Target value: {target_value}")
        if(current_level>target_value):
            # Inner loop to refine the threshold
            for j in range(50):  # 10 sub-iterations
                print(f"Sub-iteration {j + 1}/50")
                # Calculate the threshold for this sub-iteration
                threshold = current_level - (reduction_ratio * (current_level - target_value))
                threshold = max(threshold, target_value)  # Ensure threshold does not drop below the target value

                # Select points based on the threshold
                filter.selectPoints(threshold=threshold)

                # Check how many points are selected
                selected_points = [p for p in chunk.tie_points.points if p.selected]
                selected_count = len(selected_points)
                selected_percentage = (selected_count / total_points) * 100
                print(f"Selected {selected_count} points ({selected_percentage:.2f}% of total).")

                # Break if the selected points exceed the threshold percentage
                if selected_percentage >= threshold_percent:
                    print(f"Selected points exceed {threshold_percent}% of total. Breaking sub-iteration.")
                    break

                # Update the current level for the next sub-iteration
                current_level = threshold

            # Delete selected points
            if len(selected_points) != 0:
                chunk.tie_points.removeSelectedPoints()
                print(f"Deleted {len(selected_points)} points.")
            
                # Optimize cameras
                try:
                    chunk.optimizeCameras(
                        fit_f=camera_optimize_params.get("fit_f", True),
                        fit_cx=camera_optimize_params.get("fit_cx", True),
                        fit_cy=camera_optimize_params.get("fit_cy", True),
                        fit_k1=camera_optimize_params.get("fit_k1", True),
                        fit_k2=camera_optimize_params.get("fit_k2", True),
                        fit_k3=camera_optimize_params.get("fit_k3", True),
                        fit_k4=camera_optimize_params.get("fit_k4", False),
                        fit_p1=camera_optimize_params.get("fit_p1", True),
                        fit_p2=camera_optimize_params.get("fit_p2", True),
                        fit_b1=camera_optimize_params.get("fit_b1", False),
                        fit_b2=camera_optimize_params.get("fit_b2", False),
                        tiepoint_covariance = camera_optimize_params.get("tiepoint_covariance", False),
                        adaptive_fitting=camera_optimize_params.get("adaptive_fitting", False),
                        fit_corrections=camera_optimize_params.get("fit_corrections", False),
                        progress=progress_print
                    )
                    print("Cameras optimized successfully.")
                except Exception as e:
                    print(f"Error during camera optimization: {e}")
                    return False
            else:
                break

    # Export reference CSV and extract total error 
    output_csv_path = os.path.join(output_dir, f"filtered_reference_iter_{i + 1}.csv")
    try:
        chunk.exportReference(path=output_csv_path, format=Metashape.ReferenceFormatCSV)
        print(f"Exported reference CSV to: {output_csv_path}")
    except Exception as e:
        print(f"Error exporting reference CSV: {e}")
        return False

    # Extract Total Error from the Last Row
    total_error = None
    try:
        with open(output_csv_path, 'r') as csvfile:
            reader = list(csv.reader(csvfile, delimiter='\t'))  # Use '\t' as delimiter
            if reader:
                last_row = reader[-1]  # Get the last row
                print(f"Last row content: {last_row}")  # Debugging: Print the last row
                # Find the first non-empty value after "Total Error"
                for value in last_row:
                    stripped_value = value.strip()  # Remove whitespace
                    if stripped_value:  # Check if the value is non-empty
                        try:
                            total_error = float(stripped_value)  # Attempt to convert to float
                            break  # Stop once the first valid value is found
                        except ValueError:
                            continue  # Skip if conversion fails
                if total_error is not None:
                    print(f"Extracted total error: {total_error:.6f}")
                else:
                    print("Could not find a valid numeric value after 'Total Error'.")
    except Exception as e:
        print(f"Error reading reference CSV: {e}")
        return False

    # Check if tie points are still available
    if not chunk.tie_points.points:
        print("No more tie points left. Stopping.")

    return True

# Import shapes
def initialize_and_import_shapes_with_buffer(geojson,shape_path):
    try:
        print("Starting script...")

        doc = Metashape.app.document
        print("Metashape document accessed.")

        # Step 1: Initialize or use existing chunk named "Merged Chunk"
        chunk = None
        print("Searching for existing chunk 'Merged Chunk'...")
        for c in doc.chunks:
            if c.label == "Merged Chunk":
                chunk = c
                print("Existing chunk found:", chunk.label)
                break
        if not chunk:
            print("No existing chunk found. Creating new chunk...")
            chunk = doc.addChunk()
            chunk.label = "Merged Chunk"
            print("New chunk created:", chunk.label)

        # Step 2: Define the path to the boundary shape GeoJSON
        root_path = geojson['features'][0]['properties']['physical_root_path']
        project_path = Path(root_path)/"Tile_Param.geojson"

        # boundary_shape_path = str(project_path.as_posix())
        boundary_shape_path = r"{}".format(shape_path)

        print("Original shape path set:", boundary_shape_path)

        # Step 3: Read original GeoJSON with GeoPandas
        print("Reading original GeoJSON file...")
        gdf_original = gpd.read_file(boundary_shape_path)
        print("Original GeoDataFrame loaded.")
        print("Original CRS:", gdf_original.crs)

        # Step 4: Auto-detect UTM zone from GeoJSON centroid
        print("Auto-detecting UTM zone based on geometry centroid...")
        centroid = gdf_original.unary_union.centroid
        lon, lat = centroid.x, centroid.y
        utm_zone = int((lon + 180) / 6) + 1
        hemisphere = '6' if lat >= 0 else '7'  # Northern = 326XX, Southern = 327XX
        utm_crs = CRS.from_string(f"EPSG:32{hemisphere}{utm_zone}")
        print(f"Detected UTM zone: EPSG:32{hemisphere}{utm_zone}")

        # Step 5: Set chunk CRS to UTM
        print("Setting chunk CRS to UTM zone...")
        chunk.crs = Metashape.CoordinateSystem(utm_crs.to_string())
        print("Chunk CRS updated to:", chunk.crs.wkt)

        # Step 6: Reproject GeoDataFrame to UTM
        print("Reprojecting GeoDataFrame to UTM...")
        gdf_reprojected = gdf_original.to_crs(utm_crs)
        print("Reprojection completed.")
        print("Reprojected CRS:", gdf_reprojected.crs)

        # Step 7: Create a buffer of 10 meters
        print("Creating 10-meter buffer around geometry...")
        gdf_buffered = gdf_reprojected.copy()
        gdf_buffered.geometry = gdf_reprojected.geometry.buffer(30)
        print("Buffer created successfully.")

        # Step 8: Create temporary directory to store exported GeoJSONs
        print("Creating temporary directory for exported files...")
        with TemporaryDirectory() as tmpdir:
            print("Temporary directory created:", tmpdir)
            original_path = os.path.join(tmpdir, "original.geojson")
            buffered_path = os.path.join(tmpdir, "buffered.geojson")

            print("Exporting original shape to:", original_path)
            gdf_reprojected.to_file(original_path, driver="GeoJSON")

            print("Exporting buffered shape to:", buffered_path)
            gdf_buffered.to_file(buffered_path, driver="GeoJSON")

            # Step 9: Import original shape into Metashape
            # initial_shape_count = len(chunk.shapes)
            print("Importing original shape into Metashape...")
            
            chunk.importShapes(
                path=original_path,
                replace=False,
                boundary_type=Metashape.Shape.BoundaryType.OuterBoundary,
                format=Metashape.ShapesFormat.ShapesFormatGeoJSON,
                crs=chunk.crs,
                progress=progress_print
            )
            print("Original shape imported successfully.")
            # chunk.shapes.label = "Original_Boundary"
            chunk.shapes[-1].label = "Original_Shapes"  # Assign custom label with space
            print("Assigned label 'Original_Boundary' to original shape.")

            # Step 10: Import buffered shape into Metashape
            print("Importing buffered shape into Metashape...")
            chunk.importShapes(
                path=buffered_path,
                replace=False,
                boundary_type=Metashape.Shape.BoundaryType.NoBoundary,
                format=Metashape.ShapesFormat.ShapesFormatGeoJSON,
                crs=chunk.crs
            )
            print("Buffered shape imported successfully.")
            chunk.shapes[-1].label = "Boundary_Shapes"  # Assign custom label with space
            print("Assigned label 'Boundary_Shape' to original shape.")

        print("✅ change CRS back to original.")
        chunk.crs = Metashape.CoordinateSystem(gdf_original.crs.to_string())
        doc.save()
        print("✅ Script completed successfully.")

    except Exception as e:
        print(f"❌ Error during execution: {e}")

# Filter images by Boundary
def filter_images_by_boundary(geojson, buffer_distance=30):
    """
    Filters images in the 'Merged Chunk' based on whether their locations are inside the boundary defined by the GeoJSON.
    A buffer is applied to the GeoJSON boundary before filtering.
    Images outside the buffered boundary are disabled.

    Parameters:
        geojson (dict): A GeoJSON dictionary containing the boundary polygon.
        buffer_distance (float): The buffer distance in meters to expand the boundary.
    """
    # Open the Metashape project
    doc = Metashape.app.document

    # Select the chunk named "Merged Chunk"
    merged_chunk = next((chunk for chunk in doc.chunks if chunk.label == "Merged Chunk"), None)
    if merged_chunk is None:
        print("No chunk named 'Merged Chunk' found. Exiting...")
        return

    print(f"Selected chunk: {merged_chunk.label}")

    # Parse the GeoJSON and extract the boundary polygon
    try:
        # Extract the first feature's geometry
        features = geojson.get("features", [])
        if not features:
            print("No features found in the GeoJSON. Exiting...")
            return

        geometry = features[0].get("geometry", {})
        if geometry.get("type") != "Polygon":
            print("The GeoJSON geometry is not a Polygon. Exiting...")
            return

        # Create a Shapely Polygon from the GeoJSON coordinates
        boundary_polygon = Polygon(geometry["coordinates"][0])
        print("Successfully parsed the boundary polygon from GeoJSON.")

        # Detect the UTM zone based on the centroid of the polygon
        centroid = boundary_polygon.centroid
        lon, lat = centroid.x, centroid.y
        utm_zone = int((lon + 180) / 6) + 1
        hemisphere = '6' if lat >= 0 else '7'  # Northern = 326XX, Southern = 327XX
        utm_crs = f"EPSG:32{hemisphere}{utm_zone}"
        print(f"Detected UTM zone: {utm_crs}")

        # Reproject the polygon to UTM for buffering
        transformer_to_utm = Transformer.from_crs("EPSG:4326", utm_crs, always_xy=True)
        transformer_to_wgs84 = Transformer.from_crs(utm_crs, "EPSG:4326", always_xy=True)

        boundary_polygon_utm = transform(transformer_to_utm.transform, boundary_polygon)

        # Apply the buffer in meters
        buffered_polygon_utm = boundary_polygon_utm.buffer(buffer_distance)
        print(f"Applied buffer of {buffer_distance} meters to the boundary.")

        # Reproject the buffered polygon back to WGS84
        buffered_polygon = transform(transformer_to_wgs84.transform, buffered_polygon_utm)
        print("Reprojected buffered polygon back to WGS84.")

    except Exception as e:
        print(f"Error parsing or buffering GeoJSON: {e}")
        return

    # Iterate through all images in the chunk
    removed_count = 0
    for camera in merged_chunk.cameras:
        # Get the image location (if available)
        if not camera.reference.location:
            print(f"Image {camera.label} has no reference location. Skipping...")
            continue

        # Extract the image location (latitude, longitude)
        image_location = camera.reference.location
        image_point = Point(image_location.x, image_location.y)  # Shapely Point

        # Check if the point is inside the buffered boundary polygon
        if not buffered_polygon.contains(image_point):
            # Disable the image if it's outside the boundary
            camera.enabled = False
            removed_count += 1
            print(f"Disabled image {camera.label} as it is outside the buffered boundary.")
    print(f"Finished processing. Disabled {removed_count} images outside the buffered boundary.")
    return removed_count

# Build Dense
def build_dense_point_cloud(geojson):
    try:
        # Paths to JSON files
        processing_params_path = r"C:\Program Files\Agisoft\Metashape Pro\wingman\settings\Processing_params.json"

        # Load JSON data
        tile_params = geojson
        with open(processing_params_path, 'r') as file:
            processing_params = json.load(file)

        project_file_path = tile_params["features"][0]["properties"]["physical_project_path"]
        doc = Metashape.app.document

        filtered_chunk = next((c for c in doc.chunks if c.label == "Filtered_Chunk"), None)
        if not filtered_chunk:
            print("Error: Chunk 'Filtered_Chunk' not found.")
            return

        print(f"Using chunk: {filtered_chunk.label}")

        # Step 1: Build Point Cloud (if not exists)
        def build_point_cloud(chunk):
            if chunk.point_cloud:
                print("Point cloud already exists. Skipping generation.")
                return True

            print("Building depth maps and point cloud...")
            downscale = processing_params.get("point_cloud", {}).get("downscale", 8)
            filter_mode = {
                            "MildFiltering": Metashape.MildFiltering,
                            "ModerateFiltering": Metashape.ModerateFiltering,
                            "AggressiveFiltering": Metashape.AggressiveFiltering
                            }.get(processing_params.get("point_cloud", {}).get("filter_mode", "MildFiltering"), Metashape.MildFiltering)
            subdivide_task=False
            try:
                chunk.buildDepthMaps(downscale=downscale, filter_mode=filter_mode,progress=progress_print)
                chunk.buildPointCloud(source_data=Metashape.DataSource.DepthMapsData, point_colors=True, point_confidence=True,progress=progress_print)
                doc.save()
                print("Point cloud built and project saved.")
                return True
            except Exception as e:
                print(f"Error building point cloud: {e}")
                return False

        if not build_point_cloud(filtered_chunk):
            print("Failed to build point cloud. Exiting.")
            return

        # Step 2: Save and Reload Project
        try:
            doc.save()
            doc.open(doc.path)
            print("Project saved and reloaded successfully.")
        except Exception as e:
            print(f"Error saving or reloading project: {e}")

    except Exception as e:
        print(f"Error during execution: {e}")

# Crop and clean Dense
def filter_dense_point_cloud(geojson):
    try:
        doc = Metashape.app.document
        filtered_chunk = next((c for c in doc.chunks if c.label == "Filtered_Chunk"), None)

        # Step 1: Delete Points Outside Buffered Boundary
        buffered_shape = next((s for s in filtered_chunk.shapes if s.label == "Boundary_Shapes"), None)
        if buffered_shape:
            try:
                filtered_chunk.point_cloud.selectPointsByShapes([buffered_shape])  # Pass as a list of Shape objects
                print("Selected points by shape...")
                filtered_chunk.point_cloud.cropSelectedPoints()
                print("Cropped selected points...")
                print("Removed points outside buffered boundary.")
            except Exception as e:
                print(f"Error deleting points outside boundary: {e}")
        else:
            print("Warning: Boundary_Shapes shape not found. Skipping boundary filtering.")

        # Step 2: Filter Points by Confidence
        print("Filtering and removing low-confidence points...")
        try:
            filtered_chunk.point_cloud.setConfidenceFilter(min_confidence=0, max_confidence=2)
            filtered_chunk.point_cloud.removePoints(list(range(128)))
            filtered_chunk.point_cloud.resetFilters()
            print("Removed low-confidence points (0–2).")
        except Exception as e:
            print(f"Error filtering by confidence: {e}")

        # Step 3: Save and Reload Project
        try:
            doc.save()
            doc.open(doc.path)
            print("Project saved and reloaded successfully.")
        except Exception as e:
            print(f"Error saving or reloading project: {e}")

        return True

    except Exception as e:
        print(f"Error during local processing tasks: {e}")
        return False

# Build Mesh
def build_mesh(geojson):
    processing_params_path = r"\\172.22.38.27\Data_Factory\agisoft_settings\Processing_params.json"

    # Load JSON data safely
    def load_json(file_path):
        try:
            with open(file_path, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading {file_path}: {str(e)}")
            return None

    processing_params = load_json(processing_params_path)
    if not processing_params:
        return

    # Open Metashape project
    doc = Metashape.app.document
    filtered_chunk = next((c for c in doc.chunks if c.label == "Filtered_Chunk"), None)
    if not filtered_chunk:
        print("Error: Chunk 'Filtered_Chunk' not found.")
        return

    # Build Mesh if needed
    mesh_params = processing_params.get("mesh", {})

    # Helper to safely evaluate Metashape enum-like strings
    def get_enum_value(value_str, default=None):
        try:
            # Safely evaluate the string to get the enum value
            return eval(value_str)
        except (NameError, SyntaxError, TypeError):
            return default

    # Get parameters with fallbacks
    surface_type = getattr(Metashape.SurfaceType, mesh_params.get("surface_type", "Arbitrary"), Metashape.SurfaceType.Arbitrary)
    interpolation = getattr(Metashape.Interpolation, mesh_params.get("interpolation", "EnabledInterpolation"), Metashape.Interpolation.EnabledInterpolation)
    
    face_count = get_enum_value(
        mesh_params.get("face_count"),
        default=Metashape.FaceCount.LowFaceCount
    )
    
    source_data = get_enum_value(
        mesh_params.get("source_data"),
        default=Metashape.DataSource.DepthMapsData
    )

    vertex_colors = mesh_params.get("vertex_colors", False)
    vertex_confidence = mesh_params.get("vertex_confidence", True)
    volumetric_masks = mesh_params.get("volumetric_masks", False)
    keep_depth = mesh_params.get("keep_depth", True)
    trimming_radius = mesh_params.get("trimming_radius", 10)
    subdivide_task = mesh_params.get("subdivide_task", False)

    # Build the model
    try:
        filtered_chunk.buildModel(
            surface_type=surface_type,
            interpolation=interpolation,
            face_count=face_count,
            source_data=source_data,
            vertex_colors=vertex_colors,
            vertex_confidence=vertex_confidence,
            volumetric_masks=volumetric_masks,
            keep_depth=keep_depth,
            trimming_radius=trimming_radius,
            subdivide_task=subdivide_task,
            progress=progress_print
        )
        print("Mesh built successfully.")
    except Exception as e:
        print(f"Mesh build failed: {e}")
        return

# Build DEM
def build_dem(geojson):
    # Path to Processing_params.json
    processing_params_path = r"\\172.22.38.27\Data_Factory\agisoft_settings\Processing_params.json"

    # Helper function to load JSON files safely
    def load_json(file_path):
        try:
            with open(file_path, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading {file_path}: {str(e)}")
            return None

    # Load processing parameters
    processing_params = load_json(processing_params_path)
    if not processing_params:
        return

    # Open current Metashape document
    doc = Metashape.app.document
    if not doc:
        print("Error: No active Metashape document found.")
        return

    # Find the filtered chunk
    filtered_chunk = next((c for c in doc.chunks if c.label == "Filtered_Chunk"), None)
    if not filtered_chunk:
        print("Error: Chunk 'Filtered_Chunk' not found.")
        return

    print(f"Building DEM for chunk: {filtered_chunk.label}")

    # Get DEM parameters from JSON
    dem_params = processing_params.get("dem", {})

    # Safely resolve enum values
    source_data = getattr(Metashape.DataSource, dem_params.get("source_data", "PointCloudData"), Metashape.DataSource.PointCloudData)
    interpolation = getattr(Metashape.Interpolation, dem_params.get("interpolation", "EnabledInterpolation"), Metashape.Interpolation.EnabledInterpolation)

    # Extract boolean and numeric parameters
    flip_x = dem_params.get("flip_x", False)
    flip_y = dem_params.get("flip_y", False)
    flip_z = dem_params.get("flip_z", False)
    resolution = dem_params.get("resolution", 0.1)  # 0 = auto
    subdivide_task = dem_params.get("subdivide_task", False)

    # Optional: Handle classes (for filtering point cloud)
    classes = dem_params.get("classes", [0])  # Default: class 0 (unclassified)
    if isinstance(classes, list):
        classes = [int(c) for c in classes]
    else:
        classes = []

    print(f"DEM Parameters: Resolution={resolution}, Source={source_data}, Classes={classes}")

    # Build the DEM
    try:
        filtered_chunk.buildDem(
            source_data=source_data,
            interpolation=interpolation,
            flip_x=flip_x,
            flip_y=flip_y,
            flip_z=flip_z,
            resolution=resolution,
            subdivide_task=subdivide_task,
            classes=classes,
            progress=progress_print
        )
        print("✅ DEM built successfully.")
    except Exception as e:
        print(f"❌ Failed to build DEM: {e}")
        return

    # Save and reload the project to ensure changes are applied
    try:
        doc.save()
        print("💾 Project saved successfully after building DEM.")

        # Reload the project
        doc.open(doc.path)
        print("🔁 Project reloaded successfully after building DEM.")
    except Exception as e:
        print(f"⚠️ Error saving or reloading project after building DEM: {e}")

# Build Ortho
def build_orthomosaic(geojson):
    # Path to Processing_params.json
    processing_params_path = r"\\172.22.38.27\Data_Factory\agisoft_settings\Processing_params.json"

    # Helper function to load JSON files safely
    def load_json(file_path):
        try:
            with open(file_path, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading {file_path}: {str(e)}")
            return None

    # Load processing parameters
    processing_params = load_json(processing_params_path)
    if not processing_params:
        return

    # Open current Metashape document
    doc = Metashape.app.document
    if not doc:
        print("Error: No active Metashape document found.")
        return

    # Find the filtered chunk
    filtered_chunk = next((c for c in doc.chunks if c.label == "Filtered_Chunk"), None)
    if not filtered_chunk:
        print("Error: Chunk 'Filtered_Chunk' not found.")
        return

    print(f"Building orthomosaic for chunk: {filtered_chunk.label}")

    # Get orthomosaic parameters from JSON
    ortho_params = processing_params.get("orthomosaic", {})

    # Safely resolve enum values
    surface_data = getattr(Metashape.DataSource, ortho_params.get("surface_data", "ModelData"), Metashape.DataSource.ModelData)
    blending_mode = getattr(Metashape.BlendingMode, ortho_params.get("blending_mode", "MosaicBlending"), Metashape.BlendingMode.MosaicBlending)

    # Extract boolean and numeric parameters
    fill_holes = ortho_params.get("fill_holes", True)
    ghosting_filter = ortho_params.get("ghosting_filter", False)
    cull_faces = ortho_params.get("cull_faces", False)
    refine_seamlines = ortho_params.get("refine_seamlines", False)
    resolution = ortho_params.get("resolution", 0)  # 0 = auto
    flip_x = ortho_params.get("flip_x", False)
    flip_y = ortho_params.get("flip_y", False)
    flip_z = ortho_params.get("flip_z", False)
    subdivide_task = ortho_params.get("subdivide_task", False)

    print(f"Orthomosaic Parameters: Resolution={resolution}, Surface Data={surface_data}, Blending Mode={blending_mode}")

    # Build the orthomosaic
    if not filtered_chunk.orthomosaic:
        try:
            filtered_chunk.buildOrthomosaic(
                surface_data=surface_data,
                blending_mode=blending_mode,
                fill_holes=fill_holes,
                ghosting_filter=ghosting_filter,
                cull_faces=cull_faces,
                refine_seamlines=refine_seamlines,
                resolution=resolution,
                flip_x=flip_x,
                flip_y=flip_y,
                flip_z=flip_z,
                subdivide_task=subdivide_task,
                progress=progress_print
            )
            print("✅ Orthomosaic built successfully.")
        except Exception as e:
            print(f"❌ Orthomosaic build failed: {e}")
            return
    else:
        print("ℹ️ Orthomosaic already exists. Skipping build.")

    # Save project after building orthomosaic
    try:
        doc.save()
        print("💾 Project saved successfully after building orthomosaic.")
    except Exception as e:
        print(f"⚠️ Error saving project after building orthomosaic: {e}")

# Export Ortho, DEM & Reprot
def export_dem_ortho_report(geojson):
    # Path to Processing_params.json
    processing_params_path = r"\\172.22.38.27\Data_Factory\agisoft_settings\Processing_params.json"

    # Load processing parameters from JSON
    try:
        with open(processing_params_path, 'r') as f:
            params = json.load(f).get("export", {})
        print("✅ Successfully loaded processing parameters.")
    except Exception as e:
        print(f"❌ Failed to load processing parameters: {e}")
        return

    # Extract geojson properties
    imagery_data_props = geojson.get("features", [{}])[0].get("properties", {})
    path_of_imagery_data = imagery_data_props.get("physical_img_data_path")
    path_of_imagery_report = imagery_data_props.get("physical_img_report_path")
    tile_name = os.path.basename(path_of_imagery_data)

    # Build output paths using file names from JSON
    dem_file_name = params.get("dem_file_name", "dem.tif")
    orthomosaic_file_name = params.get("orthomosaic_file_name", "ortho.tif")
    report_file_name = params.get("report_file_name", "report.pdf")

    dem_path = os.path.join(path_of_imagery_data, f"{tile_name}_{dem_file_name}")
    orthomosaic_path = os.path.join(path_of_imagery_data, f"{tile_name}_{orthomosaic_file_name}")
    report_path = os.path.join(path_of_imagery_report, f"{tile_name}_{report_file_name}")

    # Open Metashape project
    doc = Metashape.app.document
    filtered_chunk = next((c for c in doc.chunks if c.label == "Filtered_Chunk"), None)
    if not filtered_chunk:
        print("❌ Error: Chunk 'Filtered_Chunk' not found.")
        return

    # Export DEM / Ortho using dynamic parameters
    def export_raster(chunk, output_path, raster_type, source_data, param_prefix):
        try:
            format_enum = eval(params[f"{param_prefix}_format"])
            resolution = params.get(f"{param_prefix}_resolution", 0.1)
            write_kml = params.get(f"{param_prefix}_write_kml", False)
            write_world = params.get(f"{param_prefix}_write_world", False)
            write_alpha = params.get(f"{param_prefix}_write_alpha", False)
            embed_transform = params.get(f"{param_prefix}_embed_transform", False)
            clip_to_boundary = params.get(f"{param_prefix}_clip_to_boundary", False)
            tiff_compression = eval(params.get(f"{param_prefix}_tiff_compression", "Metashape.TiffCompressionNone"))

            chunk.exportRaster(
                path=output_path,
                format=format_enum,
                image_format=Metashape.ImageFormat.ImageFormatPNG if write_alpha else Metashape.ImageFormat.ImageFormatJPEG,
                dx=resolution,
                dy=resolution,
                write_kml=write_kml,
                write_world_file=write_world,
                write_alpha=write_alpha,
                embed_transform=embed_transform,
                clip_to_boundary=clip_to_boundary,
                tiff_compression=tiff_compression,
                source_data=source_data,
                nodata_value=0
            )
            print(f"✅ Exported {raster_type} to: {output_path}")
        except Exception as e:
            print(f"❌ Export failed ({raster_type}): {e}")

    # Export DEM
    export_raster(
        chunk=filtered_chunk,
        output_path=dem_path,
        raster_type="DEM",
        source_data=Metashape.DataSource.ElevationData,
        param_prefix="dem"
    )

    # Export Orthomosaic
    export_raster(
        chunk=filtered_chunk,
        output_path=orthomosaic_path,
        raster_type="Orthomosaic",
        source_data=Metashape.DataSource.OrthomosaicData,
        param_prefix="orthomosaic"
    )

    # Save and reload project after exporting
    try:
        doc.save()
        print("💾 Project saved successfully after exporting DEM and orthomosaic.")
        doc.open(doc.path)
        print("🔁 Project reloaded successfully.")
    except Exception as e:
        print(f"⚠️ Error saving or reloading project: {e}")

    # Export Report
    try:
        filtered_chunk.exportReport(report_path,progress=progress_print)
        print(f"📄 Report exported: {report_path}")
    except Exception as e:
        print(f"❌ Report export failed: {e}")

    # Final save
    try:
        doc.save()
        print("📦 Project saved after all exports.")
    except Exception as e:
        print(f"⚠️ Error saving final project state: {e}")

# Build & Export DTM 
def create_dtm_with_terrain_analysis(geojson):
    # Path to the JSON file containing terrain classification parameters
    processing_params_path = r"C:\Program Files\Agisoft\Metashape Pro\wingman\settings\Processing_params.json"

    # Open the active project
    doc = Metashape.app.document
    if not doc or not doc.path:
        print("No project open. Exiting...")
        return

    # Select the chunk named "Filtered Chunk"
    filtered_chunk = next((chunk for chunk in doc.chunks if chunk.label == "Filtered_Chunk"), None)
    if filtered_chunk is None:
        print("No chunk named 'Filtered_Chunk' found. Exiting...")
        return

    print(f"Selected chunk: {filtered_chunk.label}")

    # Step 1: Load Terrain Classification Parameters from JSON
    try:
        with open(processing_params_path, 'r') as file:
            terrain_params = json.load(file)
    except Exception as e:
        print(f"Error loading terrain parameters from JSON: {e}")
        return

    # Step 2: Calculate Average Slope and Standard Deviation
    def calculate_slope_and_std(chunk):
        try:
            # Ensure the DEM exists
            if chunk.elevation is None:
                print("DEM does not exist. Building DEM first...")
                chunk.buildDem(
                    source_data=Metashape.DataSource.PointCloudData,
                    interpolation=Metashape.Interpolation.EnabledInterpolation,
                    resolution=0.1  # Default resolution: 0.1 meters
                )
                print("DEM built successfully.")

            # Get elevation data
            dem = chunk.elevation
            if dem is None:
                print("Failed to retrieve DEM. Exiting...")
                return None, None

            slopes = []
            for row in range(dem.height):
                for col in range(dem.width):
                    z_value = dem[row, col]
                    if z_value is None or z_value == float('inf'):
                        continue  # Skip invalid values

                    # Calculate slope using neighboring pixels
                    neighbors = [
                        dem[row - 1, col] if row > 0 else None,
                        dem[row + 1, col] if row < dem.height - 1 else None,
                        dem[row, col - 1] if col > 0 else None,
                        dem[row, col + 1] if col < dem.width - 1 else None
                    ]
                    valid_neighbors = [n for n in neighbors if n is not None]
                    if not valid_neighbors:
                        continue

                    # Compute height differences
                    height_diffs = [abs(z_value - n) for n in valid_neighbors]
                    avg_height_diff = sum(height_diffs) / len(height_diffs)

                    # Calculate slope (rise over run)
                    slope = math.degrees(math.atan(avg_height_diff / dem.resolution))
                    slopes.append(slope)

            # Calculate average slope and standard deviation
            avg_slope = statistics.mean(slopes)
            slope_std = statistics.stdev(slopes)
            print(f"Average Slope: {avg_slope:.2f}°, Standard Deviation: {slope_std:.2f}")
            return avg_slope, slope_std
        except Exception as e:
            print(f"Error calculating slope and standard deviation: {e}")
            return None, None

    print("Calculating average slope and standard deviation...")
    avg_slope, slope_std = calculate_slope_and_std(filtered_chunk)
    if avg_slope is None or slope_std is None:
        print("Failed to calculate slope metrics. Exiting...")
        return

    terrain_params = terrain_params.get("dtm", {})
    # Step 3: Determine Terrain Complexity and Fetch Parameters
    def determine_classification_parameters(avg_slope, slope_std, terrain_params):
        if avg_slope < 5 and slope_std < 2:
            # Flat terrain
            return terrain_params["flat"]
        elif avg_slope < 15 and slope_std < 5:
            # Moderately complex terrain
            return terrain_params["moderately_complex"]
        else:
            # Highly complex terrain
            return terrain_params["highly_complex"]

    print("Determining ground point classification parameters based on terrain complexity...")
    classification_params = determine_classification_parameters(avg_slope, slope_std, terrain_params)
    print(f"Classification Parameters: {classification_params}")

    # Step 4: Classify Ground Points
    def classify_ground_points(chunk, params):
        try:
            print("Classifying ground points...")
            chunk.classifyGroundPoints(
                max_angle=params["max_angle"],
                max_distance=params["max_distance"],
                cell_size=params["cell_size"],
                erosion_radius=0.0,
                keep_existing=False
            )
            print("Ground points classified successfully.")
        except Exception as e:
            print(f"Error classifying ground points: {e}")

    classify_ground_points(filtered_chunk, classification_params)

    # Step 5: Build DTM
    def build_dtm(chunk):
        try:
            print("Building DTM...")
            chunk.buildDem(
                source_data=Metashape.DataSource.PointCloudData,
                interpolation=Metashape.Interpolation.EnabledInterpolation,
                classes=[Metashape.PointClass.Ground],
                resolution=0.1  # Default resolution: 0.1 meters
            )
            print("DTM built successfully.")
        except Exception as e:
            print(f"Error building DTM: {e}")

    build_dtm(filtered_chunk)

    # Save the project
    try:
        doc.save()
        print(f"Project saved at: {doc.path}")
    except Exception as e:
        print(f"Error saving project: {e}")


# Add a GUI button to the toolbar
def add_gui_button():
    # reading data from args
    tile_name = sys.argv[1]  
    print("tile name: ", tile_name)

    # read the GeoJSON data from provied path 
    tile_json = os.path.join(r"C:\Users\Aakashe\Documents", tile_name, "Tile.geojson")
    print(f"Looking for: {tile_json}")
    
    try:
        with open(tile_json, 'r') as file:
            data = json.loads(file.read())
            print("GeoJSON is loaded successfully.")
    except Exception as e:
        print("GeoJSON file is not found.")
        print("error:", e)

    print("Download Required files...")
    update_geojson = setup_initial_download(geojson=data)
    
    print("Start creating project .psx...")
    create_project_from_json(geojson=update_geojson)

    print("Start Importing Images...")
    import_images_from_folders(geojson=update_geojson)
    
    print("Start Importing CSV...")
    import_csv_and_merge_chunks(geojson=update_geojson)

    print("Start importing and buffer shape...")
    initialize_and_import_shapes_with_buffer(geojson=update_geojson,shape_path=tile_json)

    print("Start removing outside images...")
    removed_images=filter_images_by_boundary(geojson=update_geojson)

    print("Start Aligning photos...")
    align_process(geojson=update_geojson,removed_count=removed_images)

    print("Open project and mark GCPs manually...")
    gcp_marking = mark_gcp(geojson=update_geojson)
    
    if not gcp_marking:
        print("GCP marking is pending or was not updated. Exiting workflow.")
        exit()  # Stops the entire script

    print("GCP marking is True, continue with the rest of the pipeline")
    print("Start Tie point Filtering...")
    filter_tie_points_and_clean(geojson=update_geojson)

    print("Start Dense point Cloud...")
    build_dense_point_cloud(geojson=update_geojson)

    print("Start Removeing outer and low confidence points...")
    filter_dense_point_cloud(geojson=update_geojson)

    print("Building Mesh...")
    build_mesh(geojson=update_geojson)

    print("Building DEM...")
    build_dem(geojson=update_geojson)

    print("Building Ortho...")
    build_orthomosaic(geojson=update_geojson)

    # print("Exporting Ortho, DEM, reprot...")
    # export_dem_ortho_report(geojson=update_geojson)

    # print("Creating & Exporting  DTM...")
    # create_dtm_with_terrain_analysis(geojson=update_geojson)


# Run the function to add the GUI button
add_gui_button()