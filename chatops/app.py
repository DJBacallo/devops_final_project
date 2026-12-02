import os
import re
import hmac
import hashlib
import logging
import threading
import requests

from flask import Flask, request, jsonify
from dotenv import load_dotenv

from event_store import (
    initialize_database,
    claim_event,
    release_event
)

from ticket_store import (
    initialize_tickets,
    create_ticket,
    get_ticket_by_message
)

from jenkins_results import monitor_audit

load_dotenv()

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

WEBHOOK_SECRET = os.getenv("WEBEX_WEBHOOK_SECRET")
WEBEX_TOKEN = os.getenv("WEBEX_BOT_TOKEN")
WEBEX_ROOM_ID = os.getenv("WEBEX_ROOM_ID")

JENKINS_URL = os.getenv("JENKINS_URL", "").rstrip("/")
JENKINS_USER = os.getenv("JENKINS_USER")
JENKINS_TOKEN = os.getenv("JENKINS_API_TOKEN")

ALLOWED_USERS = {
    user.strip()
    for user in os.getenv("WEBEX_ALLOWED_USERS", "").split(",")
    if user.strip()
}

if not all([
    WEBHOOK_SECRET,
    WEBEX_TOKEN,
    WEBEX_ROOM_ID,
    JENKINS_URL,
    JENKINS_USER,
    JENKINS_TOKEN
]) or not ALLOWED_USERS:
    raise RuntimeError("Missing ChatOps configuration")

initialize_database()
initialize_tickets()

WEBEX_API = "https://webexapis.com/v1"
JOB_NAME = "DevOps-Security-Audit"


def send_webex_message(text):
    response = requests.post(
        f"{WEBEX_API}/messages",
        headers={
            "Authorization": f"Bearer {WEBEX_TOKEN}"
        },
        json={
            "roomId": WEBEX_ROOM_ID,
            "text": text
        },
        timeout=20
    )
    response.raise_for_status()


def trigger_jenkins():
    response = requests.post(
        f"{JENKINS_URL}/job/{JOB_NAME}/build",
        auth=(JENKINS_USER, JENKINS_TOKEN),
        timeout=20,
        allow_redirects=False
    )

    if response.status_code not in (201, 202):
        raise RuntimeError(
            f"Jenkins returned HTTP {response.status_code}"
        )

    queue_url = response.headers.get("Location")

    if not queue_url:
        raise RuntimeError(
            "Jenkins did not return a queue location"
        )

    return queue_url


def monitor_and_notify(queue_url):
    """Monitor Jenkins and send the audit results."""

    try:
        result = monitor_audit(queue_url)

        build_number = result["build_number"]
        jenkins_result = result["jenkins_result"]
        summary = result["summary"]

        if jenkins_result != "SUCCESS":
            send_webex_message(
                "DevOps Security Audit Failed\n\n"
                f"Jenkins Build: #{build_number}\n"
                f"Build Result: {jenkins_result}\n"
                "Please check Jenkins for details."
            )
            return

        if not isinstance(summary, dict):
            raise ValueError("Missing security summary")

        message = (
            "DevOps Security Audit Completed\n\n"
            f"Jenkins Build: #{build_number}\n"
            f"HIGH Vulnerabilities: {summary['high']}\n"
            f"CRITICAL Vulnerabilities: {summary['critical']}\n"
            f"Security Score: {summary['score']}/100\n"
            f"Assessment: {summary['status']}\n\n"
            "Security assessment generated automatically "
            "using Jenkins, Docker, Trivy, and Python."
        )

        send_webex_message(message)

        app.logger.info(
            "Audit results delivered for build #%s",
            build_number
        )

    except Exception:
        app.logger.exception(
            "Unable to complete audit monitoring"
        )

        try:
            send_webex_message(
                "DevOps Security Audit Notification Error\n\n"
                "The audit was requested, but the final "
                "results could not be delivered.\n"
                "Please check Jenkins."
            )
        except requests.exceptions.RequestException:
            app.logger.exception(
                "Unable to send failure notification"
            )


def process_ticket(sender_id, description, message_id):
    """Create or retrieve a ticket and notify Webex."""

    description = description.strip()

    if not description:
        send_webex_message(
            "Help Desk Ticket\n\n"
            "Please include a description of the issue.\n\n"
            "Example:\n"
            "@DevOps /ticket Printer not working in Room 105"
        )
        return

    if len(description) > 1000:
        send_webex_message(
            "Ticket description is too long.\n"
            "Please limit the description to 1000 characters."
        )
        return

    ticket = create_ticket(
        requester_id=sender_id,
        description=description,
        message_id=message_id
    )

    send_webex_message(
        "Help Desk Ticket Created\n\n"
        f"Ticket Number: {ticket['ticket_number']}\n"
        f"Status: {ticket['status']}\n"
        f"Description: {ticket['description']}"
    )

    app.logger.info(
        "Ticket processed: %s",
        ticket["ticket_number"]
    )


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "online",
        "application": "DevOps Security Assistant"
    }), 200


@app.route("/webhook", methods=["POST"])
def webhook():
    payload = request.get_data()

    signature = request.headers.get(
        "X-Spark-Signature", ""
    )

    expected = hmac.new(
        WEBHOOK_SECRET.encode("utf-8"),
        payload,
        hashlib.sha1
    ).hexdigest()

    if not hmac.compare_digest(
        signature.lower(),
        expected
    ):
        return jsonify({
            "error": "Invalid webhook signature"
        }), 401

    event = request.get_json(silent=True)

    if not isinstance(event, dict):
        return jsonify({"error": "Invalid JSON"}), 400

    if (
        event.get("resource") != "messages"
        or event.get("event") != "created"
    ):
        return jsonify({"status": "ignored"}), 200

    data = event.get("data") or {}

    message_id = data.get("id")
    room_id = data.get("roomId")
    sender_id = data.get("personId")

    if room_id != WEBEX_ROOM_ID or not message_id:
        return jsonify({"status": "ignored"}), 200

    if sender_id not in ALLOWED_USERS:
        app.logger.info("Unauthorized sender ignored")
        return jsonify({"status": "ignored"}), 200

    if not claim_event(message_id):
        return jsonify({"status": "duplicate"}), 200

    build_submitted = False
    ticket_created = False

    try:
        response = requests.get(
            f"{WEBEX_API}/messages/{message_id}",
            headers={
                "Authorization": f"Bearer {WEBEX_TOKEN}"
            },
            timeout=15
        )
        response.raise_for_status()

        message = response.json()
        text = message.get("text", "").strip()

        match = re.search(
            r"(?<!\S)/(audit|ticket)(?=\s|$)",
            text,
            re.IGNORECASE
        )

        if not match:
            return jsonify({"status": "ignored"}), 200

        command = match.group(1).lower()

        app.logger.info(
            "Authorized command: /%s",
            command
        )

        if command == "audit":
            queue_url = trigger_jenkins()
            build_submitted = True

            app.logger.info(
                "Jenkins build queued: %s",
                queue_url
            )

            worker = threading.Thread(
                target=monitor_and_notify,
                args=(queue_url,),
                daemon=True
            )
            worker.start()

            try:
                send_webex_message(
                    "Security audit requested successfully.\n"
                    "Jenkins has accepted the build.\n"
                    "The vulnerability scan is now queued."
                )
            except requests.exceptions.RequestException:
                app.logger.exception(
                    "Audit acknowledgment failed"
                )

        elif command == "ticket":
            description = text[match.end():].strip()

            # Create the ticket before sending its response.
            if description and len(description) <= 1000:
                ticket = create_ticket(
                    requester_id=sender_id,
                    description=description,
                    message_id=message_id
                )
                ticket_created = True

                send_webex_message(
                    "Help Desk Ticket Created\n\n"
                    f"Ticket Number: {ticket['ticket_number']}\n"
                    f"Status: {ticket['status']}\n"
                    f"Description: {ticket['description']}"
                )

                app.logger.info(
                    "Ticket processed: %s",
                    ticket["ticket_number"]
                )
            else:
                process_ticket(
                    sender_id,
                    description,
                    message_id
                )

        return jsonify({
            "status": "processed",
            "command": command
        }), 200

    except requests.exceptions.RequestException:
        app.logger.exception("ChatOps API request failed")

        # Preserve the claim after a build or ticket is
        # created to avoid repeating the side effect.
        if not build_submitted and not ticket_created:
            release_event(message_id)

        return jsonify({"error": "API request failed"}), 503

    except (RuntimeError, ValueError):
        app.logger.exception("ChatOps processing failed")
        return jsonify({"error": "Processing failed"}), 503


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )