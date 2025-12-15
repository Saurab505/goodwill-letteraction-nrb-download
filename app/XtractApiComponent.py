import time
import requests
import json
import os
from qrlib.QRComponent import QRComponent
from qrlib.QRUtils import get_secret
from datetime import datetime, timedelta
from app.Constants import QUICKXTRACT_BASE_URL, API_PREFIX

# QUICKXTRACT APIs
FILE_UPLOAD_API = "ocr/create/"
FILE_LIST_API = "ocr/list/"


class XtractApiComponent(QRComponent):
    def __init__(self):
        vault = get_secret("xtract_credentials")
        self.username = vault["username"]
        self.password = vault["password"]
        self._access_token = None
        self._last_login_time = None
        self.login_url = QUICKXTRACT_BASE_URL + API_PREFIX + "users/token-auth/"

    def get_access_token(self):
        self._login()
        return self._access_token

    def _login(self):
        if self._last_login_time is None or (
            datetime.now() - self._last_login_time
        ) > timedelta(minutes=5):
            payload = {"email": self.username, "password": self.password}
            retries = 5
            for attempt in range(retries):
                try:
                    response = requests.post(self.login_url, data=payload)
                    if response.status_code == 200:
                        self._access_token = response.json()["access_token"]
                        self._last_login_time = datetime.now()
                        return
                    else:
                        print(f"Login failed with status code: {response.status_code}")
                        raise Exception("Login failed")
                except requests.exceptions.RequestException as e:
                    print(f"Error logging in (attempt {attempt + 1}/{retries}): {e}")
                    if attempt < retries - 1:
                        time.sleep(2**attempt)
                    else:
                        raise

    def upload_file(self, file_path):
        if not self._access_token:
            self.get_access_token()
            
        headers = {'Authorization': f"Bearer {self._access_token}"}
        url = QUICKXTRACT_BASE_URL + API_PREFIX + FILE_UPLOAD_API
        template = "Letter Action"
        data = {"template": template, "ocr_enabled": "true"}
        
        try:
            with open(file_path, 'rb') as f:
                files = {"pdf_file": f}
                response = requests.post(url, headers=headers, files=files, data=data)

            if response.status_code in (201, 202):
                print("File uploaded successfully")
                return response.json() ,response.status_code

            else:
                print(f"Upload failed with status code: {response.status_code}")
                raise Exception(f"Upload failed: {response.text}")
                
        except Exception as e:
            print(f"File upload failed with error: {e}")
            raise

    def list_documents(self):
        if not self._access_token:
            self.get_access_token()

        headers = {"Authorization": f"Bearer {self._access_token}"}
        url = QUICKXTRACT_BASE_URL + API_PREFIX + FILE_LIST_API

        try:
            response = requests.get(url, headers=headers)
            if response.status_code == 200:
                return response.json()
            else:
                print(
                    f"Failed to retrieve documents with status code: {response.status_code}"
                )
                raise Exception(f"List failed: {response.text}")
        except Exception as e:
            print(f"Error retrieving documents: {e}")
            raise
    
    