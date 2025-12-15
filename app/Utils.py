import re
import os
import shutil
import subprocess
from datetime import datetime , timedelta
import fitz
import nepali_datetime
from pathlib import Path

from qrlib.QRUtils import display

def delete_all_files_and_subfolders(folder_path):
    # Check if the directory exists
    if os.path.exists(folder_path):
        # Iterate over all files and directories in the folder
        for root, dirs, files in os.walk(folder_path, topdown=False):
            # Delete all files
            for name in files:
                file_path = os.path.join(root, name)
                os.remove(file_path)
                display(f"Deleted file: {file_path}")
                
            # Delete all subdirectories
            for name in dirs:
                dir_path = os.path.join(root, name)
                shutil.rmtree(dir_path)
                display(f"Deleted directory: {dir_path}")

        display(f"All files and folders inside '{folder_path}' have been deleted.")
    else:
        display(f"The directory '{folder_path}' does not exist.")



def task_kill(process_name: str):  # type: ignore
    call = "TASKLIST", "/FI", "imagename eq %s" % process_name
    # use buildin check_output right away
    output = subprocess.check_output(call).decode()
    # check in last line for process name
    last_line = output.strip().split("\r\n")[-1]
    if last_line:
        subprocess.run(["taskkill", "/F", "/IM", f"{process_name}"])
    else:
        pass

def standardize_date_format(date_obj, format="%Y-%m-%d"):
    """
    Convert any date object to a standard string format for easy comparison.
    
    Args:
        date_obj: Either a datetime.date object, string date, or BS date string
        format: The output format string (default: YYYY-MM-DD)
        
    Returns:
        A formatted date string or None if conversion fails
    """
    if not date_obj:
        return None
    
    date_formats = [
        "%Y-%m-%d %H:%M:%S",  # Format: 1949-06-16 00:00:00
        "%Y-%m-%d",           # Format: 1949-06-16
        "%d/%m/%Y",           # Format: 16/06/1949
        "%m/%d/%Y",           # Format: 06/16/1949
        "%Y%m%d",             # Format: 19490616
        "%d-%m-%Y",           # Format: 16-06-1949
        "%m-%d-%Y",           # Format: 06-16-1949
        "%b %d, %Y",          # Format: Jun 16, 1949
        "%d %b %Y",           # Format: 16 Jun 1949
    ]
    
    for date_format in date_formats:
        try:
            date_obj = datetime.strptime(str(date_obj), date_format)
            return date_obj.strftime("%Y%m%d")
        except (ValueError, TypeError):
            continue
    
    return None




def get_current_date() -> str:
    now = datetime.now()
    return str(now.strftime("%Y-%m-%d %H:%M:%S"))


def get_yesterday_date() -> str:
    current_date = datetime.now()
    yesterday = current_date - timedelta(days=1)
    # Extract the date component
    date_of_yesterday = yesterday.date()
    return str(date_of_yesterday.strftime("%Y-%m-%d")).strip()


def close_edge():
    call = "TASKLIST", "/FI", "imagename eq msedge.exe"
    tasks = subprocess.check_output(call).decode().split("\r\n")
    arr1 = []
    for task in tasks:
        m = re.match("(.+?) +(\d+) (.+?) +(\d+) +(\d+.* K).*", task)
        if m is not None:
            arr1.append(
                {
                    "image": m.group(1),
                    "pid": m.group(2),
                    "session_name": m.group(3),
                    "session_num": m.group(4),
                    "mem_usage": m.group(5),
                }
            )
    for item in arr1:
        call1 = (
            'wmic path Win32_PerfFormattedData_PerfProc_Process where "IDProcess=%s" get PercentProcessorTime'
            % item["pid"]
        )

        output1 = subprocess.check_output(call1).decode()

        last_line = output1.strip().split("\r\n")[-1]
        print(last_line)
        print(type(last_line))

        if len(last_line) > 0:
            percent = int(last_line)
            if percent >= 65:
                subprocess.run(["taskkill", "/pid", f'{item["pid"]}', "/f"])

def is_file_size_valid(file_path, max_size_mb=4):
    """Check if the file size is less than or equal to max_size_mb (default: 4MB)."""
    try:
        if not os.path.isfile(file_path):
            raise FileNotFoundError(f"The file '{file_path}' does not exist.")
        
        file_size_bytes = os.path.getsize(file_path)
        max_size_bytes = max_size_mb * 1024 * 1024 

        return file_size_bytes <= max_size_bytes
    except Exception as e:
        print("The file size is not valid.")
        raise e

def convert_date(date_str):
    try:
        # Parse the input date string
        date_obj = datetime.strptime(date_str, "%m/%d/%Y")
        # Format it in the desired output format
        return date_obj.strftime("%Y-%m-%d")
    except ValueError:
        return "Invalid date format"
    
def convert_bs_to_ad(nepali_date):
    """Convert Bikram Sambat date to Gregorian (AD) date and return in YYYY-MM-DD format."""
    if not nepali_date:
        return None
    
    nepali_date_str = str(nepali_date)
    
    try:
        year, month, day = map(int, nepali_date_str.split('-'))        
        nepali_date_obj = nepali_datetime.date(year, month, day)        
        gregorian_datetime_obj = nepali_date_obj.to_datetime_date()        
        return gregorian_datetime_obj.strftime("%Y-%m-%d")
    
    except (ValueError, AttributeError) as e:
        return None
    

def file_present(folder_path, filename):
    file_path = os.path.join(folder_path, filename)
    return os.path.isfile(file_path)


def rename_file_stem(filepath):
    try:
        file_path = Path(filepath)
        if not file_path.exists():
            print(f"Error: File not found at {filepath}")
            return None
        stem = file_path.stem
        new_stem = stem.replace('.', '_').replace(',','_')
        new_filepath = file_path.with_stem(new_stem)
        os.rename(file_path, new_filepath)  
        return new_filepath
    except Exception as e:
        print(f"An error occurred: {e}")
        return None



def check_pdf_file(file_path):
    try:
        with open(file_path,"rb"):
            doc = fitz.open(file_path)
            if len(doc)==0:
                print("No pages found in the document")
                return None,None
            return doc, doc.page_count
    except Exception as e:
        print(f"Error openeing file : {e}")
        return None,None
