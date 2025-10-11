# gunicorn.conf.py
# Config ya Gunicorn kwa MesejiMasta Webhook (Render-friendly)

import os

# -------- Core --------
bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"  # Render huweka PORT ki-automatik
worker_class = "gthread"

# Ruhusu overrides kupitia env; weka defaults nzuri kwa instance ndogo (free/1X)
workers = int(os.environ.get("WEB_CONCURRENCY", "2"))
threads = int(os.environ.get("GTHREADS", "4"))

# -------- Timeouts --------
timeout = int(os.environ.get("WEB_TIMEOUT", "90"))  # muda wa max request
graceful_timeout = int(os.environ.get("WEB_GRACEFUL", "30"))  # muda wa graceful shutdown
keepalive = int(os.environ.get("WEB_KEEPALIVE", "5"))

# -------- Logs --------
# Tumia stdout/stderr ili Render ikamate logs
accesslog = "-"
errorlog = "-"
loglevel = os.environ.get("WEB_LOGLEVEL", "info")

# -------- Limits (hiari, salama kwa headers ndefu kidogo) --------
limit_request_line = int(os.environ.get("WEB_LIMIT_REQ_LINE", "8190"))
limit_request_fields = int(os.environ.get("WEB_LIMIT_REQ_FIELDS", "100"))
limit_request_field_size = int(os.environ.get("WEB_LIMIT_REQ_FIELD_SIZE", "8190"))

# -------- (Hiari) Throttling ya memory leaks kwa muda mrefu --------
# Washa ukihitaji tu; inasaidia recycle workers baada ya requests nyingi
max_requests = int(os.environ.get("WEB_MAX_REQUESTS", "0"))  # 0 = off
max_requests_jitter = int(os.environ.get("WEB_MAX_REQUESTS_JITTER", "0"))
