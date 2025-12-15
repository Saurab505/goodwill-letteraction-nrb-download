""""Component that downloads the Letter Action from NRB Websites and store in FTP Directory"""
import os
import time
from pathlib import Path
import Constants as CONSTANTS
from RPA.Browser.Selenium import Selenium, FirefoxOptions, FirefoxProfile

from app.Utils import check_pdf_file
from qrlib.QRComponent import QRComponent
from qrlib.QRUtils import display, get_secret

BROWSER = 'firefox'
options = FirefoxOptions()

class NRBComponent(QRComponent):
    def __init__(self):
        super().__init__()
        self.browser = Selenium(auto_close=False)
        self.browser_profile_path = None
        self.executable_driver = None
        self._load_nrb_vault()

        self.profile_obj = FirefoxProfile(self.browser_profile_path)
        self.download_dir = CONSTANTS.DOWNLOAD_PATH
        os.makedirs(self.download_dir, exist_ok=True)

        self.profile_obj.set_preference("browser.download.dir", self.download_dir)
        self.profile_obj.set_preference(
            "browser.download.folderList", 2
        )  # 0: Default, 1: Desktop, 2: Custom
        self.profile_obj.set_preference(
            "browser.download.manager.showWhenStarting", False
        )
        self.profile_obj.set_preference(
            "browser.download.manager.showAlertOnComplete", False
        )
        self.profile_obj.set_preference(
            "browser.helperApps.neverAsk.saveToDisk", "application/pdf"
        )  # Mime type to download without asking
        self.profile_obj.set_preference(
            "pdfjs.disabled", True
        )  # Always open PDFs externally
        self.profile_obj.set_preference("permissions.default.desktop-notification", 1)
        self.profile_obj.set_preference("browser.zoom.siteSpecific", False)
        self.profile_obj.set_preference("layout.css.devPixelsPerPx", "0.7")
        

    def open_nrb(self):
        try:
            self.logger.info("Opening NRB website...")
            self.browser.open_browser(
                url=self.api_url, 
                browser='firefox',
                ff_profile_dir=self.profile_obj,
                executable_path=self.executable_driver,
                alias="nrb",
                options=options,
            )
            self.browser.maximize_browser_window()
            time.sleep(2)
        except Exception as e:
            self.logger.error("Unable to open the NRB website.")
            raise e
        
    def close_browser(self):
        if self.browser.get_window_handles():
            self.browser.close_all_browsers()

    def _load_nrb_vault(self):
        try:
            secrets = get_secret("nrb_cred")            
            self.api_url = secrets.get("nrb_url")
            self.username = secrets.get("username")
            self.password = secrets.get("password")
            self.browser_profile_path = secrets.get('browser_profile_path')
            self.executable_driver = secrets.get('executable_driver')

            if not all([self.api_url, self.username, self.password, self.executable_driver, self.browser_profile_path]):
                raise ValueError("Missing required configuration values")
                
        except Exception as e:
            raise

    def login(self):
        """Log in to the NRB website with provided credentials."""
        xpath = {
            "username": "//input[@name='login']",
            "password": "//input[@name='password']",
            "login": "//button",
        }
        try:
            self.logger.info("Logging in to NRB site...")
            self.browser.wait_until_element_is_visible(xpath['username'])
            self.browser.input_text(xpath['username'], self.username)
            self.browser.input_text(xpath['password'], self.password)
            self.browser.click_button(xpath['login'])
            time.sleep(2)
        except Exception as e:
            self.logger.error("Unable to login to NRB site.")
            raise e
        
    
    def logout_nrb(self):
        logger = self.run_item.logger
        logger.info("logging out from NRB")
        self.browser.wait_until_element_is_visible("//button[@class='btn btn-secondary dropdown-toggle dropdown-toggle-split']",timeout=30)
        self.wait_and_click("//button[@class='btn btn-secondary dropdown-toggle dropdown-toggle-split']")
        self.browser.wait_until_element_is_visible("//a[@class='dropdown-item btn btn-sm btn-outline-secondary']",timeout=30)
        self.wait_and_click("//a[@class='dropdown-item btn btn-sm btn-outline-secondary']")
        logger.info("Successfully logged out from NRB")
        
    def close_browser(self):
        if self.browser.get_window_handles():
            self.browser.close_all_browsers()

    def get_table_data(self):
        """
        This method will retrieve data from the table on the NRB page
        and return a list of available links to download the Letter Actions.
        """
        try:
            xpath = {
                'table': "//table", 
                'tablerow': "//tr",  
                'tbody': '//tbody', 
            }

            self.logger.info("Fetching table data from NRB website...")
            rows = self.browser.get_webelements(xpath['tablerow'])
            table_data = []

            display(f"Number of rows found: {len(rows)}")
            for i, row in enumerate(rows):
                if i == len(rows) -1:
                    break
                row_xpath = f"{xpath['tbody']}/tr[{i + 1}]"
                data = {
                    'sn': self.browser.get_text(f"{row_xpath}/td[1]").strip(),
                    'name': self.browser.get_text(f"{row_xpath}/td[2]").strip(),
                    'link': self.browser.get_element_attribute(f"{row_xpath}/td[2]/span/a", "href"),
                    'link_xpath': f"{row_xpath}/td[2]/span/a",
                    'fiscal_year': self.browser.get_text(f"{row_xpath}/td[4]").strip(),
                }
                table_data.append({
                    'sn': data['sn'],
                    'name': data['name'],
                    'fiscal_year': data['fiscal_year'],
                    'link': data['link'],
                    'link_xpath': data["link_xpath"]
                })
            return table_data

        except Exception as e:
            self.logger.error(f"An error occurred while fetching table data: {e}")
            return []

    def wait_and_click(self, xpath, timeout=30):
        self.browser.wait_until_element_is_visible(xpath, timeout=timeout)
        self.browser.click_element(xpath)

    def download_file(self, xpath: str, pdf_dir: str, timeout: int = 30):
        """
        Download the file from the provided link and save it to the specified path.
        Assumes the directory will only contain the downloaded file.
        """
        try:
            self.logger.info(f"Downloading file from: {xpath}")
            self.wait_and_click(xpath)
            time.sleep(2)
            
            start_time = time.time()
            while time.time() - start_time < timeout:
                files = os.listdir(pdf_dir)
                if files: 
                    file_name = files[0] 
                    self.logger.info(f"File successfully downloaded: {file_name}")
                    file_path = Path(pdf_dir) / file_name
                    doc, metadata = check_pdf_file(file_path)
                    if doc:
                        self.logger.info(f"File is a valid PDF document.")
                        return file_path
                time.sleep(3)
            
            self.logger.error(f"No file found in the directory after {timeout} seconds.")
            raise FileNotFoundError("No file downloaded in the specified time.")
        
        except Exception as e:
            self.logger.error(f"An error occurred while downloading the file: {e}")
            raise e