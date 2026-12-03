import os
import json
import uuid
import zipfile
import tarfile
import shutil
from datetime import datetime

def generate_task_id(user_id: str) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    random_suffix = str(uuid.uuid4().int)[:6]
    return f"{user_id}_{timestamp}_{random_suffix}"

def save_task_info(task_id: str, info: dict):
    import threading
    lock = threading.Lock()
    with lock:
        task_dir = os.path.join(os.path.dirname(__file__), "..", "tasks")
        os.makedirs(task_dir, exist_ok=True)
        task_file = os.path.join(task_dir, f"{task_id}.json")
        with open(task_file, "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=2)

def load_task_info(task_id: str) -> dict:
    task_dir = os.path.join(os.path.dirname(__file__), "..", "tasks")
    task_file = os.path.join(task_dir, f"{task_id}.json")
    if os.path.exists(task_file):
        with open(task_file, "r", encoding="utf-8") as f:
            return json.load(f)
    return None

def format_size(bytes_size: int) -> str:
    if bytes_size < 1024:
        return f"{bytes_size} B"
    elif bytes_size < 1024 * 1024:
        return f"{bytes_size / 1024:.2f} KB"
    elif bytes_size < 1024 * 1024 * 1024:
        return f"{bytes_size / (1024 * 1024):.2f} MB"
    else:
        return f"{bytes_size / (1024 * 1024 * 1024):.2f} GB"

def extract_zip(zip_path: str, target_dir: str) -> bool:
    try:
        os.makedirs(target_dir, exist_ok=True)
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(target_dir)
        return True
    except Exception as e:
        print(f"Failed to extract zip: {e}")
        return False

def extract_tar(tar_path: str, target_dir: str) -> bool:
    try:
        os.makedirs(target_dir, exist_ok=True)
        with tarfile.open(tar_path, 'r:*') as tar_ref:
            tar_ref.extractall(target_dir)
        return True
    except Exception as e:
        print(f"Failed to extract tar: {e}")
        return False

def scan_directory_for_logs(dir_path: str, extensions: list = None) -> list:
    if extensions is None:
        extensions = [".log", ".txt", ".gz", ".zip", ".tar", ".tar.gz"]
    
    result = []
    for root, dirs, files in os.walk(dir_path):
        for file in files:
            file_path = os.path.join(root, file)
            _, ext = os.path.splitext(file.lower())
            if ext in extensions:
                result.append({
                    "path": file_path,
                    "name": file,
                    "size": os.path.getsize(file_path)
                })
    return result

def cleanup_temp_dir(temp_dir: str):
    if os.path.exists(temp_dir):
        try:
            shutil.rmtree(temp_dir)
        except Exception as e:
            print(f"Failed to cleanup temp dir: {e}")