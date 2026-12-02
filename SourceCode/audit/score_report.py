import json
import sys
from pathlib import Path

def analyze_report(report_path):
    with open(report_path, "r", encoding="utf-8") as file:
        report = json.load(file)

    high = 0
    critical = 0

    for result in report.get("Results", []):
        for vuln in result.get("Vulnerabilities") or []:
            severity = vuln.get("Severity", "").upper()

            if severity == "HIGH":
                high += 1
            elif severity == "CRITICAL":
                critical += 1

    score = max(0, 100 - (high * 10) - (critical * 20))
    status = "PASS" if score >= 90 and critical == 0 else "FAIL"

    summary = {
        "high": high,
        "critical": critical,
        "total": high + critical,
        "score": score,
        "status": status
    }

    return summary


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python3 score_report.py trivy-report.json")
        sys.exit(1)

    report_path = Path(sys.argv[1])

    try:
        summary = analyze_report(report_path)
    except (OSError, ValueError) as error:
        print(f"Unable to analyze report: {error}", file=sys.stderr)
        sys.exit(1)

    output_path = report_path.with_name("security-summary.json")

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4)

    print("Security Audit Summary")
    print("----------------------")
    print(f"HIGH vulnerabilities: {summary['high']}")
    print(f"CRITICAL vulnerabilities: {summary['critical']}")
    print(f"Total vulnerabilities: {summary['total']}")
    print(f"Security score: {summary['score']}/100")
    print(f"Assessment: {summary['status']}")
    print(f"Summary saved to: {output_path}")