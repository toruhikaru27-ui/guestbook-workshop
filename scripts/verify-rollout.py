"""Deploy two image tags and roll back using one PostgreSQL volume."""

import argparse
import json
import os
import subprocess
from urllib.request import Request, urlopen
from uuid import uuid4

COMPOSE = ["docker", "compose", "-f", "compose.yaml", "-f", "compose.release.yaml"]


def request(base_url, path, message=None):
    if message is None:
        req = Request(base_url + path)
    else:
        req = Request(
            base_url + path,
            data=json.dumps(message).encode(),
            headers={"Content-Type": "application/json"},
        )
    with urlopen(req, timeout=5) as response:
        return json.load(response)


def deploy(image, base_url):
    env = dict(os.environ, GUESTBOOK_IMAGE=image)
    subprocess.run([*COMPOSE, "pull", "app"], check=True, env=env)
    subprocess.run(
        [*COMPOSE, "up", "-d", "--wait", "--no-build", "app"], check=True, env=env
    )
    version = image.rsplit(":v", 1)[1]
    assert request(base_url, "/health") == {"status": "ok"}
    assert request(base_url, "/version") == {"version": version}
    print(f"v{version}: healthy", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous")
    parser.add_argument("candidate")
    parser.add_argument("--url", default="http://127.0.0.1:3000")
    args = parser.parse_args()
    base_url = args.url.rstrip("/")

    before = {"author": "Release check", "text": f"Before upgrade {uuid4()}"}
    after = {"author": "Release check", "text": f"After upgrade {uuid4()}"}

    deploy(args.previous, base_url)
    assert request(base_url, "/messages", before) == {"ok": True}

    deploy(args.candidate, base_url)
    assert before in request(base_url, "/messages")
    assert request(base_url, "/messages", after) == {"ok": True}

    deploy(args.previous, base_url)
    messages = request(base_url, "/messages")
    assert before in messages and after in messages
    print("Rollback verified: messages from both versions are present.", flush=True)


if __name__ == "__main__":
    main()
