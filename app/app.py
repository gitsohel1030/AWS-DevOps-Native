import os
import socket
from flask import Flask, jsonify

app = Flask(__name__)

# Bump this before a deploy to visually confirm which version is serving
# traffic during a blue/green shift.
APP_VERSION = os.environ.get("APP_VERSION", "v1")


@app.route("/")
def index():
    return jsonify({
        "message": "Hello from the AWS DevOps Pro blue/green demo",
        "version": APP_VERSION,
        "host": socket.gethostname(),
    })


@app.route("/health")
def health():
    # Target group health check hits this. Keep it fast and dependency-free.
    return jsonify({"status": "healthy"}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
