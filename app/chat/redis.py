import os
import redis


client = redis.Redis.from_url(
    f"redis://{os.environ['REDIS_URI']}:{os.environ['REDIS_PORT']}",
    decode_responses=True
)