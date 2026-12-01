"""Gunicorn supervises Uvicorn workers: process management from Gunicorn, async I/O from Uvicorn."""
import multiprocessing
import os

bind = os.getenv("BIND", "0.0.0.0:8000")
worker_class = "uvicorn.workers.UvicornWorker"
workers = int(os.getenv("WEB_CONCURRENCY", min(4, multiprocessing.cpu_count() * 2 + 1)))
graceful_timeout = 20
timeout = 30
keepalive = 5
accesslog = "-"
errorlog = "-"
