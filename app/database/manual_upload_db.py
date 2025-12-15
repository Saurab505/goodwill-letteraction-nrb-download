from enum import Enum
from typing import Dict, List, Optional
from app.database.base import BaseDBComponent


class UploadStatus(Enum):
    PENDING = "pending"          # Upload is pending
    IN_PROGRESS = "in_progress"  # Upload is in progress
    COMPLETED = "completed"      # Upload is completed
    FAILED = "failed"            # Upload failed

class ManualUploadDB(BaseDBComponent):
    """Handles database operations for NRB records"""

    TABLE_NAME = "manual_uploads"
    
    def __init__(self):
        super().__init__()

    def create_manual_uploads_table(self):
        query = f"""
            CREATE TABLE IF NOT EXISTS manual_uploads (
                id SERIAL PRIMARY KEY,
                file_name TEXT NOT NULL UNIQUE,
                upload_status VARCHAR(55) NOT NULL DEFAULT 'pending',
                error_message TEXT
            );

            -- Create index on file_name for faster lookups
            CREATE INDEX IF NOT EXISTS idx_manual_uploads_file_name
            ON {self.TABLE_NAME}(file_name);

            -- Create index on upload_status for filtering by status
            CREATE INDEX IF NOT EXISTS idx_manual_uploads_upload_status
            ON {self.TABLE_NAME}(upload_status);
            """

        self.execute_query(query)
        self.logger.info(f"Created/verified table manual_uploads")
        self.logger.info(f"Created/verified table {self.TABLE_NAME}")


    def get_manual_upload_record(self, file_name: str) -> Optional[Dict[str, any]]:
        """Retrieves a single record. Corrected to use fetch_one=True."""
        query = f"SELECT * FROM {self.TABLE_NAME} WHERE file_name = %s"
        record = self.execute_query(query, (file_name,), fetch_one=True)
        
        if record:

            return dict(record)
        return None

    def insert_manual_upload_record(self, file_name: str) -> Dict[str, any]:
        """Inserts a new record. Corrected to use %s placeholders."""
        query = f"INSERT INTO {self.TABLE_NAME} (file_name, upload_status) VALUES (%s, %s)"
        initial_status = UploadStatus.PENDING.value
        
        self.execute_query(query, (file_name, initial_status))
        
        self.logger.info(f"Inserted new manual upload record for file: {file_name}")
        return {
            "file_name": file_name,
            "upload_status": initial_status,
            "error_message": None
        }

    def update_manual_upload_record(self, file_name: str, upload_status: UploadStatus, error_message: Optional[str] = None) -> Dict[str, any]:
        """Updates a record. Corrected to use %s placeholders."""
        query = f"""
            UPDATE {self.TABLE_NAME}
            SET upload_status = %s, error_message = %s
            WHERE file_name = %s
        """
        
        self.execute_query(query, (upload_status.value, error_message, file_name))
        
        self.logger.info(f"Updated manual upload record for '{file_name}' to status '{upload_status.value}'")
        return {
            "file_name": file_name,
            "upload_status": upload_status.value,
            "error_message": error_message
        }
    
