from datetime import datetime,timedelta
import os

TIMEOUT = 60

##DATE FORMATTING
today_date = datetime.now()
YEAR = today_date.strftime("%Y")
MONTH = today_date.strftime("%b").upper()
DAY = today_date.strftime("%d")
current_db_date = datetime.now().strftime('%Y-%m-%d')

QUICKXTRACT_BASE_URL = "http://192.168.215.191:8001/"
API_PREFIX = "api/v1/"

##PATHS
EXECUTABLE_DRIVER = os.path.join("C:\chromedriver", "chromedriver.exe")
DOWNLOAD_PATH = os.path.join(os.getcwd(), "DOWNLOAD_DIRECTORY")
FTP_SHARED_FOLDER = "OTHER AUTHORITES"

# CTRO_LC_TRANSMITTED = rf"\\fileserver.sbl.com\CTRO\LC Transmitted\{YEAR}\{MONTH}\{DAY}"
# CTRO_LC_SETTLED = rf"\\fileserver.sbl.com\CTRO\LC Settled\{YEAR}\{MONTH}\{DAY}"