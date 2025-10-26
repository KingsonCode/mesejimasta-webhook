# mesejimasta_site/webhook/queue.py
import os

import redis
from rq import Queue

_redis = redis.from_url(os.environ["REDIS_URL"])
q = Queue("campaigns", connection=_redis)
