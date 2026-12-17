import os
import socket
import time
import logging
import sys
from concurrent.futures import ThreadPoolExecutor

from flask import Flask, jsonify, request

VERSION = "1.0"
MAX_SECONDS = 15

app = Flask(__name__)

@app.route("/api/message")
def message():
    return jsonify(message="Hello from Python! - v2", application="Kubernetes homework")


@app.route("/api/info")
def info():
    return jsonify(hostname=socket.gethostname(), version=VERSION)


@app.route("/api/compute")
def compute():
    try:
        seconds = float(request.args.get("seconds", 5))
    except ValueError:
        seconds = 5.0
    seconds = max(0.0, min(seconds, MAX_SECONDS))

    start = time.time()
    count = 0
    n = 2
    while time.time() - start < seconds:
        if all(n % d for d in range(2, int(n ** 0.5) + 1)):
            count += 1
        n += 1
    return jsonify(
        hostname=socket.gethostname(),
        execution_time=round(time.time() - start, 2),
        calculation="prime numbers",
        result=count,
    )


@app.route("/health")
def health():
    return jsonify(status="ok"), 200


def run_load_generator():
    import requests

    logging.basicConfig(
        level=logging.INFO,
        stream=sys.stdout,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    log = logging.getLogger("loadgen")

    backend = os.environ["BACKEND_URL"].rstrip("/")
    interval = float(os.environ.get("REQUEST_INTERVAL", "1"))
    duration = float(os.environ.get("COMPUTE_DURATION", "5"))
    concurrency = int(os.environ.get("CONCURRENT_REQUESTS", "3"))

    log.info("Load generator started: url=%s interval=%s duration=%s concurrency=%s",
             backend, interval, duration, concurrency)

    def one_request(i):
        try:
            r = requests.get(f"{backend}/api/compute",
                             params={"seconds": duration},
                             timeout=duration + 20)
            data = r.json()
            log.info("req %d: status=%d host=%s time=%s result=%s",
                     i, r.status_code, data.get("hostname"),
                     data.get("execution_time"), data.get("result"))
        except Exception as e:
            log.error("req %d failed: %s", i, e)

    while True:
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            list(pool.map(one_request, range(concurrency)))
        time.sleep(interval)


if __name__ == "__main__":
    mode = os.environ.get("APP_MODE", "server")
    if mode == "load-generator":
        run_load_generator()
    else:
        app.run(host="0.0.0.0", port=5000)
