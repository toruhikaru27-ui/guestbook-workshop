"""Check the running Compose stack, then generate and observe a real alert."""

import base64
import json
import os
import subprocess
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

APP = f"http://127.0.0.1:{os.getenv('APP_PORT', '3000')}"
PROMETHEUS = f"http://127.0.0.1:{os.getenv('PROMETHEUS_PORT', '9090')}"
GRAFANA = f"http://127.0.0.1:{os.getenv('GRAFANA_PORT', '3001')}"


def get_json(url, headers=None):
    with urlopen(Request(url, headers=headers or {}), timeout=5) as response:
        return json.load(response)


def status(url):
    try:
        with urlopen(url, timeout=5) as response:
            return response.status
    except HTTPError as error:
        return error.code


def wait_for(description, check, timeout=60):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        try:
            if check():
                print(f"PASS: {description}", flush=True)
                return
        except (URLError, TimeoutError):
            pass
        sleep(1)
    raise RuntimeError(f"Timed out: {description}")


def compose(*args):
    return subprocess.run(["docker", "compose", *args], check=True)


def check_database_outage():
    wait_for("PostgreSQL ready before outage", lambda: status(APP + "/ready") == 200)
    try:
        compose("stop", "db")
        assert status(APP + "/health") == 200
        assert status(APP + "/ready") == 503
        print("PASS: /health=200 and /ready=503 with PostgreSQL stopped", flush=True)
    finally:
        compose("up", "-d", "--wait", "db")
    wait_for("PostgreSQL ready after restart", lambda: status(APP + "/ready") == 200)


def check_monitoring():
    def target_up():
        targets = get_json(PROMETHEUS + "/api/v1/targets")["data"]["activeTargets"]
        return any(
            t["labels"]["job"] == "guestbook" and t["health"] == "up" for t in targets
        )

    wait_for("Prometheus target guestbook is UP", target_up)
    password = os.environ["GRAFANA_ADMIN_PASSWORD"]
    credentials = base64.b64encode(f"admin:{password}".encode()).decode()
    headers = {"Authorization": f"Basic {credentials}"}
    wait_for(
        "Grafana RED dashboard has three provisioned panels",
        lambda: len(get_json(GRAFANA + "/api/dashboards/uid/guestbook-red", headers)
                    ["dashboard"]["panels"]) == 3,
    )
    wait_for(
        "Grafana provisioned datasource can reach Prometheus",
        lambda: get_json(GRAFANA + "/api/datasources/uid/guestbook-prometheus/health",
                         headers)["status"] == "OK",
    )


def delivered(alert_status):
    output = subprocess.check_output(
        ["docker", "compose", "logs", "--no-color", "--no-log-prefix", "app"],
        text=True,
    )
    for line in output.splitlines():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if item.get("event") == "alert_received" and item["payload"]["status"] == alert_status:
            return True
    return False


def check_alert():
    def firing():
        alerts = get_json(PROMETHEUS + "/api/v1/alerts")["data"]["alerts"]
        return any(
            a["labels"]["alertname"] == "GuestbookHighRequestRate" and a["state"] == "firing"
            for a in alerts
        )

    with subprocess.Popen(["docker", "compose", "run", "--rm", "k6"]) as load:
        wait_for("k6 triggered GuestbookHighRequestRate (firing)", firing, timeout=100)
        wait_for("Alertmanager delivered firing alert to app JSON log",
                 lambda: delivered("firing"))
        if load.wait() != 0:
            raise RuntimeError("k6 load test failed")
    wait_for("Alertmanager delivered resolved alert to app JSON log",
             lambda: delivered("resolved"))


if __name__ == "__main__":
    check_database_outage()
    check_monitoring()
    check_alert()
