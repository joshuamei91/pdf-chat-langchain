import os
from dotenv import load_dotenv

load_dotenv()
print(os.environ['REDIS_URI'])
print(os.environ['REDIS_PORT'])


class Config:
    SESSION_PERMANENT = True
    SECRET_KEY = os.environ["SECRET_KEY"]
    SQLALCHEMY_DATABASE_URI = os.environ["SQLALCHEMY_DATABASE_URI"]
    UPLOAD_URL = "placeholder"
    CELERY = {
        "broker_url": f"redis://{os.environ['REDIS_URI']}:{os.environ['REDIS_PORT']}",
        "task_ignore_result": True,
        "broker_connection_retry_on_startup": False,
    }
