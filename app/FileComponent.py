import os
import shutil
import time
from pathlib import Path
from datetime import date
from typing import List, Optional, Tuple

from qrlib.QRComponent import QRComponent
from qrlib.QRUtils import display
from qrlib.QRProcess import QRProcess
from qrlib.QRRunItem import QRRunItem

from app import Constants
from NRBComponent import NRBComponent
from app.database import NRBTable , DownloadStatus ,UploadStatus
from app.Utils import delete_all_files_and_subfolders, rename_file_stem

class FileComponent(QRComponent):
    def __init__(self, nrb_db: NRBTable, nrb_comp: NRBComponent):
        super().__init__()
        self.nrb_db = nrb_db
        self.nrb_comp = nrb_comp
        self.shared_folder = Constants.FTP_SHARED_FOLDER
        self.download_nrb_path = Constants.DOWNLOAD_PATH

    def download_nrb_pdfs(self):
        """Download NRB PDFs,"""
        run_item: QRRunItem = QRRunItem(is_ticket=True)
        self.notify(run_item)
        logger = run_item.logger
        display("Downloading NRB PDFs")
        try:
            self.nrb_comp.open_nrb()
            self.nrb_comp.login()
            results = self.nrb_comp.get_table_data()

            display("RESULTS :",results)

            if not results:
                logger.info("No NRB records found")
                return
            
            for data in results[:5]:
            # for data in results:
                display(f"Processing NRB record: {data}")
                sn = data["sn"]
                with self.nrb_db as ndb:
                    result = ndb.get_nrb_record_by_sn(sn)

                if not result:
                    logger.info(f"NRB record not found in database: {sn}")
                    with self.nrb_db as ndb:
                        ndb.insert_nrb_record(data['sn'], data['name'], data['link'], data['fiscal_year'], DownloadStatus.PENDING.value, UploadStatus.PENDING.value )
                        result = ndb.get_nrb_record_by_sn(sn)
                        logger.info(result)

                if result['download_status'] == DownloadStatus.COMPLETED.value:
                    logger.info(f"NRB record was already Downloaded: {sn}")
                    display(f"NRB record was already Downloaded: {sn}")
                    continue

                pdf_file = self.nrb_comp.download_file(data['link_xpath'], self.download_nrb_path)
                logger.info(pdf_file)

                if pdf_file:
                    renamed_filename = rename_file_stem(pdf_file)
                    filename = os.path.basename(renamed_filename)
                    display('download complete')
                    shared_folder = self.shared_folder
                    destination_path = os.path.join(shared_folder, filename)
                    shutil.move(renamed_filename, destination_path)
                    display(f"Moved {filename} to shared folder")
                    time.sleep(1)
                    with self.nrb_db as ndb:
                        ndb.mark_as_completed(sn) # only mark download status as completed
                display(f"Successfully downloaded NRB PDF: {sn}")
                logger.info(f"Successfully downloaded NRB PDF: {sn}")


        except Exception as e:
            logger.error(f"Failed to download NRB PDFs: {str(e)}")
            run_item.report_data["Task"] = "Download NRB PDFs"
            run_item.report_data["Reason"] = f"Failed to download NRB PDFs: {str(e)}"
            run_item.set_error()
            run_item.post()
            raise e
        finally:
            display("CLOSING BROWSER")
            self.nrb_comp.close_browser()
    
