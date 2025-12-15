import time
import os
import asyncio
import shutil

from qrlib.QRProcess import QRProcess
from qrlib.QREnv import QREnv
from qrlib.QRDecorators import run_item
from qrlib.QRRunItem import QRRunItem
from qrlib.QRUtils import display

from app import Constants
from NRBComponent import NRBComponent
from XtractApiComponent import XtractApiComponent
from FileComponent import FileComponent
from app.database import NRBTable, DownloadStatus, UploadStatus , ManualUploadDB

from Utils import close_edge, delete_all_files_and_subfolders

class DefaultProcess(QRProcess):
    def __init__(self):
        super().__init__()
        self.nrb_component = NRBComponent()
        self.nrb_db = NRBTable()
        self.file_component = FileComponent(self.nrb_db, self.nrb_component)
        self.xtract_component = XtractApiComponent()
        self.manual_uploads_db = ManualUploadDB()

        self.register(self.nrb_component)
        self.register(self.nrb_db)
        self.register(self.file_component)
        self.register(self.xtract_component)
        self.register(self.manual_uploads_db)

        """other Variables"""
        self.download_path = Constants.DOWNLOAD_PATH
        self.shared_folder = Constants.FTP_SHARED_FOLDER
        os.makedirs(self.shared_folder, exist_ok=True)


    @run_item(is_ticket=False)
    def before_run(self, *args, **kwargs):
        run_item: QRRunItem = kwargs["run_item"]
        self.notify(run_item)
        logger = run_item.logger
        logger.info(" Before run.... Setting up")
        delete_all_files_and_subfolders(Constants.DOWNLOAD_PATH)

        """Login to NRB, Create DB if not exists"""
        logger.info("Setting up NRB component and database")
        display("Setting  database")
        with self.nrb_db as ndb:
            ndb.create_nrb_table()
        with self.manual_uploads_db as mudb:
            mudb.create_manual_uploads_table()
        return

    @run_item(is_ticket=False, post_success=False)
    def before_run_item(self, *args, **kwargs):
        run_item = QRRunItem(is_ticket=True)
        self.notify(run_item)
        logger = run_item.logger
        logger.info("Starting the work of before run item..")     
        run_item.set_success()
        run_item.post()

    @run_item(is_ticket=True)
    def execute_run_item(self, *args, **kwargs):
        run_item: QRRunItem = kwargs["run_item"]
        self.notify(run_item)
        logger = run_item.logger
        logger.info("Starting the work of execute run item.")

    @run_item(is_ticket=False, post_success=False)
    def after_run_item(self, *args, **kwargs):
        run_item: QRRunItem = kwargs["run_item"]
        self.notify(run_item)
        logger = run_item.logger

    @run_item(is_ticket=False, post_success=False)
    def after_run(self, *args, **kwargs):
        run_item: QRRunItem = kwargs["run_item"]
        self.notify(run_item)
        logger = run_item.logger
        logger.info("Logging out from portals....")
        try:
            self.nrb_component.logout_nrb()
            # self.nrb_component.close_browser()
        except:
            logger.info("Browser not closed properly..!! ")
            display("Browser not closed properly..!! ")

    def execute_run(self):
        run_item = QRRunItem(is_ticket=True)
        self.notify(run_item)
        logger = run_item.logger
        logger.info("Starting the work of execute run-------- ")

        """ Download Files From NRB portal"""
        self.file_component.download_nrb_pdfs()

        """ Upload files to Xtract API"""
        try:
            for file_name in os.listdir(self.shared_folder):
                file_path = os.path.join(self.shared_folder, file_name)
                
                if not os.path.isfile(file_path) or not file_name.lower().endswith(".pdf"):
                    continue
                
                # FIRST CHECK NRB TABLE FOR EXISTING RECORD
                nrb_record = None
                with self.nrb_db as nrbdb:
                    nrb_record = nrbdb.get_nrb_record_by_link(file_name)

                if nrb_record:
                    if nrb_record['upload_status'] in (UploadStatus.COMPLETED.value, UploadStatus.FAILED.value):
                        logger.info(f"Skipping NRB file '{file_name}' as it has already been processed with status: {nrb_record['upload_status']}")
                        continue
                    
                    logger.info(f"Processing NRB file: {file_name}")
                    sn = nrb_record['sn']
                    logger.info(f"Attempting to upload NRB file: {file_name} with SN: {sn}")
                    display(f"Attempting to upload NRB file: {file_name} with SN: {sn}")
                    self.upload_file_and_update_status(file_path, file_name, logger, sn=sn)

                else:
                    manual_record = None
                    with self.manual_uploads_db as mudb:
                        # CHECK MANUAL UPLOAD TABLE FOR EXISTING RECORD
                        logger.info(f"Checking manual upload record for file: {file_name}")
                        manual_record = mudb.get_manual_upload_record(file_name)
                        if not manual_record:
                            logger.info(f"New manual file detected: '{file_name}'. Adding to database.")
                            mudb.insert_manual_upload_record(file_name)
                            # Re-fetch the record to ensure we have the complete entry
                            manual_record = mudb.get_manual_upload_record(file_name)

                    if manual_record['upload_status'] in (UploadStatus.COMPLETED.value, UploadStatus.FAILED.value):
                        logger.info(f"Skipping manual file '{file_name}' as it has already been processed with status: {manual_record['upload_status']}")
                        continue

                    logger.info(f"Attempting to upload manual file: {file_name}")
                    display(f"Attempting to upload manual File: {file_name}")
                    self.upload_file_and_update_status(file_path, file_name, logger)

            logger.info("File upload process completed.")

        except Exception as e:
            logger.error(f"An error occurred during the file processing loop: {e}")

        return
    
    
    # HELPER TO UPLOAD FILE AND UPDATE DB
    def upload_file_and_update_status(self, file_path, file_name, logger, sn=None):
        """
        function to upload a file and update its status in the appropriate database table.
        """
        try:
            _, status_code = self.xtract_component.upload_file(file_path)

            if status_code in (200, 201, 202):
                logger.info(f"Successfully uploaded {file_name}.")
                display(f"Successfully uploaded file: {file_name}")
                if sn:
                    display(f"Updating NRB record for SN: {sn}")
                    logger.info(f"Updating NRB record for SN: {sn}")
                    with self.nrb_db as nrbdb:
                        nrbdb.update_nrb_record(
                            sn=sn,
                            download_status=DownloadStatus.COMPLETED.value,
                            upload_status=UploadStatus.COMPLETED.value,
                            error_message=None
                        )
                else:
                    display(f"Updating manual upload record for file: {file_name}")
                    logger.info(f"Updating manual upload record for file: {file_name}")
                    with self.manual_uploads_db as mudb:
                        mudb.update_manual_upload_record(
                            file_name=file_name,
                            upload_status=UploadStatus.COMPLETED,
                            error_message=None
                        )
            else:
                error_msg = f"Upload failed with status code: {status_code}"
                display(f"Failed to upload file: {file_name}")
                logger.error(f"Failed to upload {file_name}: {error_msg}")
                if sn:
                    with self.nrb_db as nrbdb:
                        nrbdb.update_nrb_record(
                            sn=sn,
                            download_status=DownloadStatus.COMPLETED.value,
                            upload_status=UploadStatus.FAILED.value,
                            error_message=error_msg
                        )
                else:
                    with self.manual_uploads_db as mudb:
                        # Use the updated method, passing the enum member directly
                        mudb.update_manual_upload_record(
                            file_name=file_name,
                            upload_status=UploadStatus.FAILED,
                            error_message=error_msg
                        )

        except Exception as e:
            logger.error(f"An unexpected error occurred while uploading {file_name}: {e}")
            error_msg = str(e)
            if sn:
                with self.nrb_db as nrbdb:
                    nrbdb.update_nrb_record(
                        sn=sn,
                        download_status=DownloadStatus.COMPLETED.value,
                        upload_status=UploadStatus.FAILED.value,
                        error_message=error_msg
                    )
            else:
                with self.manual_uploads_db as mudb:
                    mudb.update_manual_upload_record(
                        file_name=file_name,
                        upload_status=UploadStatus.FAILED,
                        error_message=error_msg
                    )