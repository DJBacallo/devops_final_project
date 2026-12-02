import os
import time
import requests

from dotenv import load_dotenv
from urllib.parse import urlparse

load_dotenv()

JENKINS_URL = os.getenv("JENKINS_URL", "").rstrip("/")
JENKINS_USER = os.getenv("JENKINS_USER")
JENKINS_TOKEN = os.getenv("JENKINS_API_TOKEN")

JOB_NAME = "DevOps-Security-Audit"

if not all([JENKINS_URL, JENKINS_USER, JENKINS_TOKEN]):
    raise RuntimeError("Missing Jenkins configuration")


def jenkins_get(path):
    response = requests.get(
        f"{JENKINS_URL}{path}",
        auth=(JENKINS_USER, JENKINS_TOKEN),
        timeout=15
    )
    response.raise_for_status()
    return response.json()


def wait_for_build(queue_url, timeout=120):
    """Wait for Jenkins to assign a build number."""

    queue_path = urlparse(queue_url).path

    if not queue_path.startswith("/queue/item/"):
        raise ValueError("Invalid Jenkins queue URL")

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        data = jenkins_get(
            queue_path.rstrip("/") + "/api/json"
        )

        if data.get("cancelled"):
            raise RuntimeError("Jenkins queue item cancelled")

        executable = data.get("executable")

        if executable and executable.get("number") is not None:
            return int(executable["number"])

        time.sleep(3)

    raise TimeoutError("Timed out waiting for Jenkins build")


def wait_for_completion(build_number, timeout=600):
    """Wait until the Jenkins build finishes."""

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        data = jenkins_get(
            f"/job/{JOB_NAME}/{build_number}/api/json"
        )

        if not data.get("building", True):
            return data.get("result")

        time.sleep(5)

    raise TimeoutError("Timed out waiting for build completion")


def get_security_summary(build_number):
    """Retrieve the archived security summary."""

    return jenkins_get(
        f"/job/{JOB_NAME}/{build_number}/artifact/"
        "security-summary.json"
    )


def monitor_audit(queue_url):
    """Track one audit and return its results."""

    build_number = wait_for_build(queue_url)
    result = wait_for_completion(build_number)

    summary = None

    if result == "SUCCESS":
        summary = get_security_summary(build_number)

    return {
        "build_number": build_number,
        "jenkins_result": result,
        "summary": summary
    }


if __name__ == "__main__":
    print("Jenkins Results Monitor")
    print("-----------------------")

    job = jenkins_get(
        f"/job/{JOB_NAME}/api/json"
    )

    last_build = job.get("lastBuild")

    if not last_build:
        raise SystemExit("No Jenkins builds found")

    number = last_build["number"]

    print(f"Latest build: #{number}")

    result = wait_for_completion(number, timeout=30)

    print(f"Jenkins result: {result}")

    if result == "SUCCESS":
        summary = get_security_summary(number)

        print(f"HIGH: {summary.get('high')}")
        print(f"CRITICAL: {summary.get('critical')}")
        print(f"Score: {summary.get('score')}/100")
        print(f"Assessment: {summary.get('status')}")