from enum import Enum
from typing import Dict, List, Optional
from app.database.base import BaseDBComponent

class DownloadStatus(Enum):
    PENDING = "pending"          # Download is pending
    IN_PROGRESS = "in_progress"  # Download is in progress
    COMPLETED = "completed"      # Download is completed
    FAILED = "failed"            # Download failed


class UploadStatus(Enum):
    PENDING = "pending"          # Upload is pending
    IN_PROGRESS = "in_progress"  # Upload is in progress
    COMPLETED = "completed"      # Upload is completed
    FAILED = "failed"            # Upload failed

class NRBTable(BaseDBComponent):
    """Handles database operations for NRB records"""

    TABLE_NAME = "nrb_table"

    def __init__(self):
        super().__init__()

    def create_nrb_table(self):
        """Create the NRB table if it does not already exist"""
        query = f"""
            CREATE TABLE IF NOT EXISTS {self.TABLE_NAME}(
            sn SERIAL PRIMARY KEY,        -- Primary Key sn (Serial)
            name VARCHAR(255) NOT NULL,    -- Name of the record
            link VARCHAR(255),            -- Optional link
            fiscal_year VARCHAR(10),      -- Fiscal year (could also be INTEGER)
            download_status VARCHAR(55) NOT NULL DEFAULT 'pending',  -- Default status is 'pending'
            error_message TEXT,           -- Optional error message
            attempt_count INTEGER NOT NULL DEFAULT 0,  -- Download attempt count
            last_downloaded_at TIMESTAMP, -- Last download attempt timestamp
            created_at TIMESTAMP NOT NULL DEFAULT NOW(),  -- Created at timestamp
            updated_at TIMESTAMP NOT NULL DEFAULT NOW(),   -- Updated at timestamp
            upload_status VARCHAR(55) NOT NULL DEFAULT 'pending'
            );

            -- Create index on name for faster lookups
            CREATE INDEX IF NOT EXISTS idx_nrb_name
            ON {self.TABLE_NAME}(name);

            -- Create index on download_status for filtering by status
            CREATE INDEX IF NOT EXISTS idx_nrb_download_status
            ON {self.TABLE_NAME}(download_status);
        """
        self.execute_query(query)
        self.logger.info(f"Created/verified table {self.TABLE_NAME}")

    def get_nrb_record(self, name: str) -> Optional[Dict]:
        """Get NRB record details by name"""
        query = f"""
            SELECT 
                sn, name, link, fiscal_year, download_status, error_message, attempt_count, 
                last_downloaded_at, created_at, updated_at
            FROM {self.TABLE_NAME}
            WHERE name = %s
        """
        result = self.execute_query(query, (name,), fetch_one=True)
        if result:
            return {
                "sn": result['sn'],
                "name": result['name'],
                "link": result.get('link', ''),
                "fiscal_year": result['fiscal_year'],
                "download_status": result['download_status'],
                "error_message": result.get('error_message', ''),
                "attempt_count": result['attempt_count'],
                "last_downloaded_at": result.get('last_downloaded_at'),
                "created_at": result['created_at'],
                "updated_at": result['updated_at']
            }
        return None

    def get_nrb_record_by_sn(self, sn: int) -> Optional[Dict]:
        """Get NRB record details by sn"""
        query = f"""
            SELECT 
                sn, name, link, fiscal_year, download_status, error_message, attempt_count, 
                last_downloaded_at, created_at, updated_at
            FROM {self.TABLE_NAME}
            WHERE sn = %s
        """
        result = self.execute_query(query, (sn,), fetch_one=True)
        if result:
            return {
                "sn": result['sn'],
                "name": result['name'],
                "link": result.get('link', ''),
                "fiscal_year": result['fiscal_year'],
                "download_status": result['download_status'],
                "error_message": result.get('error_message', ''),
                "attempt_count": result['attempt_count'],
                "last_downloaded_at": result.get('last_downloaded_at'),
                "created_at": result['created_at'],
                "updated_at": result['updated_at']
            }
        return None
    
    def get_nrb_record_by_link(self, name:str)->Optional[Dict]:

        link = "https://acstatus.nrb.org.np/view/" + name 

        query = f"""
            SELECT 
                sn, name, link, fiscal_year, download_status, upload_status, error_message, attempt_count, 
                last_downloaded_at, created_at, updated_at
            FROM {self.TABLE_NAME}
            WHERE link = %s
        """

        result = self.execute_query(query, (link,), fetch_one=True)
        if result:
            return {
                "sn": result['sn'],
                "name": result['name'],
                "link": result.get('link', ''),
                "fiscal_year": result['fiscal_year'],
                "download_status": result['download_status'],
                "upload_status": result['upload_status'],
                "error_message": result.get('error_message', ''),
                "attempt_count": result['attempt_count'],
                "last_downloaded_at": result.get('last_downloaded_at'),
                "created_at": result['created_at'],
                "updated_at": result['updated_at']
            }
        return None

    def get_nrb_records_by_status(self, download_status) -> List[Dict]:
        """Get all NRB records by download status"""
        query = f"""
            SELECT sn, name, download_status, attempt_count, created_at
            FROM {self.TABLE_NAME}
            WHERE download_status = %s
            ORDER BY created_at ASC
        """
        rows = self.execute_query(query, (download_status,))
        return [{
            "sn": row['sn'],
            "name": row['name'],
            "download_status": row['download_status'],
            "attempt_count": row['attempt_count'],
            "created_at": row['created_at']
        } for row in rows]

    def insert_nrb_record(self, sn: int, name: str, link: Optional[str] = None, fiscal_year: str = "",
                           download_status= 'pending', upload_status= 'pending'):
        """Insert new NRB record with initial download status and optional link and fiscal year"""
        try:
            insert_query = f"""
                INSERT INTO {self.TABLE_NAME} 
                (sn, name, link, fiscal_year, download_status, upload_status, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, NOW(), NOW())
            """
            self.execute_query(insert_query, (sn, name, link, fiscal_year, download_status, upload_status))
        except Exception as e:
            self.logger.error(f"Error inserting NRB record {name}: {e}")
            raise Exception(f"Error inserting NRB record {name}: {e}")

    def update_nrb_record(self, sn: int, download_status: str, upload_status:Optional[str], error_message: Optional[str] = None):
        """Update NRB record download status and retry count"""
        try:
            query = f"""
                UPDATE {self.TABLE_NAME}
                SET 
                    download_status = %s,
                    upload_status = %s,
                    error_message = %s,
                    attempt_count = CASE 
                        WHEN download_status = 'failed' THEN attempt_count
                        ELSE attempt_count + 1
                    END,
                    last_downloaded_at = NOW(),
                    updated_at = NOW()
                WHERE sn = %s
            """
            self.execute_query(query, (download_status, upload_status, error_message, sn))

        except Exception as e:
            self.logger.error(f"Error updating NRB record {sn}: {e}")
            raise Exception(f"Error updating NRB record {sn}: {e}")

    def mark_as_failed(self, sn: int, error_message: str):
        """Mark NRB record as failed with an error message"""
        self.update_nrb_record(sn, DownloadStatus.FAILED.value, error_message, UploadStatus.PENDING.value)

    def mark_as_completed(self, sn: int):
        """Mark NRB record as successfully completed"""
        self.update_nrb_record(sn, DownloadStatus.COMPLETED.value, UploadStatus.PENDING.value)

    def get_failed_nrb_records(self) -> List[Dict]:
        """Get all failed NRB records"""
        query = f"""
            SELECT sn, name, error_message, attempt_count, last_downloaded_at
            FROM {self.TABLE_NAME}
            WHERE download_status = 'failed'
            ORDER BY updated_at DESC
        """
        rows = self.execute_query(query)
        return [{
            "sn": row['sn'],
            "name": row['name'],
            "error_message": row['error_message'],
            "attempt_count": row['attempt_count'],
            "last_downloaded_at": row['last_downloaded_at']
        } for row in rows]

    def delete_nrb_record(self, sn: int):
        """Delete NRB record by sn"""
        try:
            query = f"""
                DELETE FROM {self.TABLE_NAME}
                WHERE sn = %s
            """
            self.execute_query(query, (sn,))
        except Exception as e:
            self.logger.error(f"Error deleting NRB record {sn}: {e}")
            raise Exception(f"Error deleting NRB record {sn}: {e}")
