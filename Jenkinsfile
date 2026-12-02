pipeline {
    agent {
        label 'ubuntu'
    }

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    stages {
        stage('Checkout Source') {
            steps {
                git branch: 'main',
                    url: 'https://github.com/DJBacallo/devops_final_project'
            }
        }

        stage('Initialize') {
            steps {
                echo 'Starting automated security audit'

                sh '''
                    python3 --version
                    docker --version
                    test -f audit/score_report.py
                '''
            }
        }

        stage('Trivy Security Scan') {
            steps {
                sh '''
                    docker run --rm \
                      -v trivy-cache:/root/.cache/ \
                      -v "$WORKSPACE:/reports" \
                      aquasec/trivy:0.76.2 image \
                      --scanners vuln \
                      --severity HIGH,CRITICAL \
                      --format json \
                      --output /reports/trivy-report.json \
                      alpine:3.20
                '''
            }
        }

        stage('Calculate Security Score') {
            steps {
                sh '''
                    python3 audit/score_report.py trivy-report.json
                '''
            }
        }

        stage('Archive Reports') {
            steps {
                archiveArtifacts(
                    artifacts: 'trivy-report.json,security-summary.json',
                    fingerprint: true
                )

                echo 'Both security reports archived successfully'
            }
        }

        stage('Complete') {
            steps {
                echo 'Automated security audit completed'
            }
        }
    }

    post {
        success {
            echo 'Security audit automation executed successfully'
        }

        failure {
            echo 'Security audit automation encountered an error'
        }
    }
}
