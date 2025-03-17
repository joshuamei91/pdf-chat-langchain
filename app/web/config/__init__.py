import os
from dotenv import load_dotenv

load_dotenv()
print(os.environ['REDIS_URI'])
print(os.environ['REDIS_PORT'])


class Config:
    DEPLOYMENT_ENVIRONMENT = os.getenv("DEPLOYMENT_ENVIRONMENT", "local")
    SESSION_PERMANENT = True
    SECRET_KEY = os.environ["SECRET_KEY"]
    SQLALCHEMY_DATABASE_URI = os.getenv("SQLALCHEMY_DATABASE_URI", "")
    DB_ENDPOINT = os.getenv("DB_ENDPOINT", "localhost")
    DB_PORT = os.getenv("DB_PORT", "5432")
    DB_USER = os.getenv("DB_USER", "postgres")
    REGION = os.getenv("REGION", "ap-southeast-1")
    DB_NAME = os.getenv("DB_NAME", "flask_db")
    UPLOAD_URL = "placeholder"
    CELERY = {
        "broker_url": f"redis://{os.environ['REDIS_URI']}:{os.environ['REDIS_PORT']}",
        "task_ignore_result": True,
        "broker_connection_retry_on_startup": False,
    }
