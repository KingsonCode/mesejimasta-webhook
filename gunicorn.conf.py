# gunicorn.conf.py
import os

port = os.getenv("PORT", "10000")  # Render huweka PORT
bind = f"0.0.0.0:{port}"

workers = int(os.getenv("WEB_CONCURRENCY", "2"))
threads = int(os.getenv("GTHREADS", "4"))

timeout = int(os.getenv("WEB_TIMEOUT", "120"))
graceful_timeout = int(os.getenv("WEB_GRACEFUL", "30"))

# optional: accesslog/errorlog for debugging
# accesslog = "-"
# errorlog = "-"
