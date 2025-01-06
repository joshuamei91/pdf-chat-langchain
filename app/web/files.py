import json
import os
import requests
import tempfile
from typing import Tuple, Dict, Any
from app.web.config import Config
import logging
import boto3
from botocore.exceptions import ClientError

# upload_url = f"{Config.UPLOAD_URL}/upload"

def upload_file(file_name, bucket, object_name=None):
    """Upload a file to an S3 bucket

    :param file_name: File to upload
    :param bucket: Bucket to upload to
    :param object_name: S3 object name. If not specified then file_name is used
    :return: True if file was uploaded, else False
    """

    # If S3 object_name was not specified, use file_name
    if object_name is None:
        object_name = os.path.basename(file_name)

    # Upload the file
    s3_client = boto3.client('s3')
    try:
        response = s3_client.upload_file(file_name, bucket, object_name)
        return True
    except ClientError as e:
        logging.error(e)
        return False


def upload(local_file_path: str) -> Tuple[Dict[str, str], int]:
    with open(local_file_path, "rb") as f:
        response = requests.post(upload_url, files={"file": f})
        return json.loads(response.text), response.status_code


def create_download_url(file_id, expiration=300):
    # return f"{Config.UPLOAD_URL}/download/{file_id}"
    
    # Generate a presigned URL for the S3 object
    s3_client = boto3.client('s3')
    try:
        response = s3_client.generate_presigned_url('get_object',
                                                    Params={'Bucket': os.environ["S3_BUCKET_NAME"],
                                                            'Key': file_id},
                                                    ExpiresIn=expiration)
    except ClientError as e:
        logging.error(e)
        return None

    # The response contains the presigned URL
    print(response)
    return response


def download(file_id):
    return _Download(file_id)


class _Download:
    def __init__(self, file_id):
        self.file_id = file_id
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = ""

    def download(self):
        self.file_path = os.path.join(self.temp_dir.name, self.file_id)
        # response = requests.get(create_download_url(self.file_id), stream=True)
        s3_client = boto3.client('s3')
        try:
            s3_client.download_file('pdf-chat-dev', self.file_id, self.file_path)
            print(f'Successfully saved S3 object to file: {self.file_path}')
        except ClientError as e:
            logging.error(e)
            raise
        
        # with open(self.file_path, "wb") as file:
        #     for chunk in response.iter_content(chunk_size=8192):
        #         file.write(chunk)

        return self.file_path

    def cleanup(self):
        self.temp_dir.cleanup()

    def __enter__(self):
        return self.download()

    def __exit__(self, exc, value, tb):
        self.cleanup()
        return False
