import os
bind = os.getenv("BIND", f"0.0.0.0:{os.getenv('PORT', '8788')}")
workers = int(os.getenv("WEB_CONCURRENCY", "2"))
threads = int(os.getenv("WEB_THREADS", "4"))
accesslog = "-"
errorlog = "-"
timeout = 60
preload_app = True
