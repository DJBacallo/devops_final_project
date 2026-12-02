# DevOps Security Automation and ChatOps

## Project Overview

This project demonstrates an automated DevOps security auditing
and IT help desk system using Jenkins, Docker, Trivy, Python,
Cisco Webex, Flask, and SQLite.

The environment runs on a dedicated Ubuntu 26.04 LTS virtual
machine using Jenkins in Docker and an SSH-connected build agent.

## Technologies

- Ubuntu 26.04 LTS
- Docker and Docker Compose
- Jenkins CI/CD
- Trivy vulnerability scanner
- Python 3
- Flask and Waitress
- Cisco Webex Messaging API
- ngrok HTTPS tunneling
- SQLite
- Git and GitHub

## System Architecture

Webex ChatOps
    |
    v
ngrok HTTPS Tunnel
    |
    v
Flask / Waitress
    |
    +-- /audit --> Jenkins --> Docker --> Trivy
    |                            |
    |                            v
    |                     Python Security Scoring
    |                            |
    |                            v
    |                     JSON Security Reports
    |                            |
    |                            v
    |                     Webex Notification
    |
    +-- /ticket --> SQLite Database
                         |
                         v
                   Webex Confirmation

## Security Audit

The /audit command triggers the DevOps-Security-Audit Jenkins
pipeline.

The pipeline performs the following operations:

1. Initializes the build environment.
2. Scans a container image using Trivy.
3. Generates a JSON vulnerability report.
4. Calculates a security score using Python.
5. Archives the security reports.
6. Returns the completed results to Webex.

The demonstration currently scans alpine:3.20, an unsupported
image used to illustrate vulnerability detection.

## Help Desk Ticket System

The /ticket command allows authorized users to submit help desk
requests through Webex.

Example:

@DevOps /ticket Printer not working in Room 105

The application creates a unique ticket number, stores the
request in SQLite, and sends confirmation to Webex.

## Security Controls

- Webex webhook HMAC signature verification
- Authorized Webex user allowlist
- SQLite duplicate-event tracking
- Unique Webex message IDs for ticket deduplication
- Jenkins API authentication
- Credentials stored in environment variables
- Git exclusions for secrets and databases

## Project Structure

Jenkinsfile
audit/score_report.py
chatops/app.py
chatops/event_store.py
chatops/ticket_store.py
chatops/jenkins_results.py
jenkins/compose.yaml
requirements.txt
.env.example

## Configuration

Python dependencies are listed in requirements.txt.

Create a Python virtual environment and install dependencies:

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

Copy the example environment configuration and supply
the required credentials securely.

Additional setup is required for Jenkins, its SSH build
agent, Docker permissions, Webex webhook registration,
and ngrok.

## Verified Testing

- Webex /audit command triggered Jenkins successfully.
- Jenkins Build #7 completed successfully.
- Trivy identified two HIGH vulnerabilities.
- No CRITICAL vulnerabilities were detected.
- The custom security score was 80/100.
- The security assessment returned FAIL.
- The security results were delivered to Webex.
- Webex /ticket created TKT-00003.
- Empty ticket descriptions were rejected.
- SQLite duplicate-event detection passed.

## Limitations

- The current demonstration uses a temporary ngrok tunnel.
- The audit monitor uses an in-process background thread.
- The ticket database is local to the Ubuntu VM.
- The application is intended for an academic demonstration,
  not production deployment.
- A full HTTP duplicate-webhook replay test has not yet
  been verified.

## Future Improvements

- Persistent background job processing
- Automated service startup
- Centralized logging and monitoring
- Ticket status management
- Additional vulnerability scanning targets
- More comprehensive automated testing


## Final GitHub CI/CD Integration Test

The DevOps security audit pipeline was successfully
migrated to a private GitHub repository.

Repository:
https://github.com/jdiazbar7/devops-final-project

The Jenkins pipeline uses Pipeline script from SCM
to retrieve the Jenkinsfile from the main branch.

### Verified Build

- Jenkins Job: DevOps-Security-Audit
- Build Number: 9
- Pipeline Result: SUCCESS
- GitHub Branch: main
- HIGH Vulnerabilities: 2
- CRITICAL Vulnerabilities: 0
- Security Score: 80/100
- Security Assessment: FAIL

Both security-summary.json and trivy-report.json
were successfully archived as Jenkins artifacts.

The security assessment was automatically delivered
to the Cisco Webex DevOps Final Project space.

This confirms the end-to-end integration of GitHub,
Jenkins, Docker, Trivy, Python, Flask, and Cisco Webex.