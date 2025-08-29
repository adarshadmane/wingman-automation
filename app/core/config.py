from dotenv import load_dotenv
import os

load_dotenv()

class Settings():
    # db credentails
    DB_USER: str = os.getenv('DB_USER')
    DB_PASSWORD: str = os.getenv('DB_PASSWORD')
    DB_HOSTNAME: str = os.getenv('DB_HOSTNAME')
    DB_PORT: str = os.getenv('DB_PORT')
    DB_NAME: str = os.getenv('DB_NAME')
    # SQL Connection string
    SQLDATABASE_URL: str =  os.getenv('SQLDATABASE_URL')


