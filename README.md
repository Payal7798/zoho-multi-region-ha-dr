# Local Multi-Region Highly Available Data Platform

A Docker-based prototype demonstrating multi-region object storage, health monitoring, read failover, data replication, reconciliation, automated testing, and application monitoring.

The project simulates two independent storage regions on a single Linux machine to explore high availability and disaster recovery.

## 1. Problem Statement

Applications that depend on storage in a single region may become unavailable when that region fails. A secondary region can improve service availability, provided the application can detect failures, access the secondary region, and maintain sufficiently consistent data.

This project explores these mechanisms using containerized storage services, a FastAPI application, health checks, replication, monitoring, and controlled failure experiments.

## 2. Objectives

- Simulate two storage regions using Docker Compose.
- Provide S3-compatible object storage with MinIO.
- Monitor regional health and report recovery decisions.
- Replicate objects between regions and verify their integrity.
- Detect conflicting objects without silently overwriting them.
- Reconcile missing objects between regions.
- Implement application-level read failover.
- Collect application metrics using Prometheus.
- Visualize request rates, latency, and server errors using Grafana.
- Test failure scenarios using automated unit and API tests.
- Document deployment, recovery procedures, and system limitations.

## 3. Technology Stack

| Technology | Purpose |
|---|---|
| Ubuntu Linux | Development environment |
| Docker Engine | Container runtime |
| Docker Compose | Multi-container orchestration |
| MinIO | S3-compatible object storage |
| FastAPI | REST API development |
| Python | Replication, health checks, and failover logic |
| Boto3 | Communication with S3-compatible storage |
| Nginx | Reverse proxy and upstream routing |
| Prometheus | Collection and storage of application metrics |
| Grafana | Visualization and monitoring dashboards |
| Environment variables and `.env` | Local configuration |
| Python pytest, unittest, and mocks | Automated testing |
| Git | Version control |
| GitHub Actions | Continuous integration and automated deployment |

## 4. Architecture

The prototype consists of six primary Docker Compose services.

| Component | Purpose | Local access |
|---|---|---|
| Region A | Primary MinIO object store | `localhost:9000` |
| Region B | Secondary MinIO object store | `localhost:9010` |
| Nginx | Reverse proxy that forwards client requests to FastAPI | `localhost:8080` |
| FastAPI | Health monitoring, recovery decisions, and application-level object retrieval with read failover | `localhost:8000` |
| Prometheus | Collects and stores application metrics | `localhost:9090` |
| Grafana | Visualizes metrics through monitoring dashboards | `localhost:3000` |

Each MinIO region uses its own persistent Docker volume.

- Region A volume: `region_a_data`
- Region B volume: `region_b_data`

The monitoring services also use persistent volumes:

- Prometheus volume: `prometheus_data`
- Grafana volume: `grafana_data`

The regions use separate buckets:

- Region A: `region-a-data`
- Region B: `region-b-data`

The application selects the appropriate endpoint and bucket for the region serving an object request.

### Read-Failover Flow

1. The API receives an object-retrieval request.
2. The application checks regional health.
3. It attempts to retrieve the object from Region A if Region A is healthy.
4. If the read fails, it attempts Region B if Region B was reported healthy by the initial health check.
5. The API returns the object and identifies the serving region in response headers.
6. If retrieval fails in both regions, the API returns an error.

### Monitoring Flow

1. A client sends an HTTP request to the application.
2. Nginx forwards the request to FastAPI.
3. FastAPI processes the request and records HTTP request metrics.
4. Prometheus periodically scrapes the metrics exposed at the API's `/metrics/` endpoint.
5. Prometheus stores the collected time-series data.
6. Grafana queries Prometheus and displays the metrics through the `Zoho HA-DR Monitoring` dashboard.

Monitoring and failover are separate responsibilities. Prometheus collects metrics, and Grafana visualizes them; the application's failover logic handles object-read fallback.

## 5. Repository Structure

```text
zoho-ha-dr/
├── app/
│   ├── api.py
│   ├── dr_decision.py
│   ├── failover.py
│   ├── health_check.py
│   ├── reconcile.py
│   ├── replicate.py
│   └── worker.py
├── nginx/
│   └── nginx.conf
├── prometheus/
│   └── prometheus.yml
├── tests/
│   ├── test_api.py
│   ├── test_dr_decision.py
│   ├── test_failover.py
│   └── test_replicate.py
├── compose.yaml
├── Dockerfile
├── requirements.txt
├── README.md
└── .gitignore
```

Additional files may exist for backups, local experiments, and test data.

## 6. Prerequisites

The project was developed in an Ubuntu Linux environment.

Required tools:

- Docker Engine
- Docker Compose
- Python 3
- Git
- Python virtual environment for local testing

Verify the installed versions:

```bash
docker --version
docker compose version
python3 --version
git --version
```

## 7. Configuration and Security

The project uses environment variables to configure storage credentials and service behavior.

The `.env` file contains local configuration and credentials. It must not be committed to the Git repository.

Configuration includes:

- MinIO root username and password.
- Grafana administrator password.

Set restrictive file permissions:

```bash
chmod 600 .env
```

Verify that `.env` is listed in `.gitignore`.

Never publish access keys, passwords, secret keys, or other credentials in screenshots or repository files.

The Grafana administrator password is supplied through the `GRAFANA_ADMIN_PASSWORD` environment variable. Do not hard-code the password in the README or commit it to version control.

## 8. Running the Project

Navigate to the project directory:

```bash
cd ~/zoho-ha-dr
```

Build and start the services:

```bash
docker compose up -d --build
```

Check container status:

```bash
docker compose ps
```

Inspect application logs:

```bash
docker compose logs --tail=50 api
```

Check API health:

```bash
curl -i http://localhost:8000/health
```

Check regional recovery status:

```bash
curl -i http://localhost:8000/recovery/status
```

Check the metrics endpoint:

```bash
curl -sS http://localhost:8000/metrics/
```

Check the Prometheus service:

```bash
curl -sS http://localhost:9090/-/healthy
```

Check the Grafana service:

```bash
curl -sS http://localhost:3000/api/health
```

These checks verify service responses. A successful API health response alone does not prove that both storage regions are available.

## 9. API Endpoints

The FastAPI application exposes these endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Returns the application root response |
| GET | `/health` | Checks application health |
| GET | `/regions` | Reports regional health information |
| GET | `/recovery/status` | Reports region availability and recovery decision |
| GET | `/objects/{object_key}` | Retrieves an object using application-level read failover |
| GET | `/metrics/` | Exposes application metrics for Prometheus |

Interactive API documentation is available at:

`http://localhost:8000/docs`

### Check Recovery Status

```bash
curl -i http://localhost:8000/recovery/status
```

When both regions are available, the expected recovery decision is `NORMAL_OPERATION`.

### Retrieve an Object

```bash
curl -i http://localhost:8000/objects/replication-verification.txt
```

The response includes headers identifying the storage region and bucket used to retrieve the object:

- `X-Storage-Region`
- `X-Storage-Bucket`
- `X-Object-Key`

### Inspect Application Metrics

```bash
curl -sS http://localhost:8000/metrics/
```

The metrics endpoint exposes HTTP request counts and request-processing duration.

The main metrics include:

- `http_requests_total`
- `http_request_duration_seconds_bucket`
- `http_request_duration_seconds_sum`
- `http_request_duration_seconds_count`

The histogram provides the observations used to calculate request-latency percentiles in Prometheus.

## 10. Monitoring and Observability

The project uses Prometheus and Grafana to monitor HTTP activity in the FastAPI application.

### Prometheus

Prometheus collects metrics from the FastAPI application's `/metrics/` endpoint.

Configuration file:

`prometheus/prometheus.yml`

The current configuration uses a five-second scrape interval.

The scrape target is:

`api:8000`

The hostname `api` is the Docker Compose service name. Prometheus uses it to reach FastAPI through the Docker Compose network.

Access Prometheus at:

`http://localhost:9090`

To inspect the health of the configured scrape target, open:

`http://localhost:9090/targets`

The `zoho-ha-dr-api` target should report `UP` when Prometheus can successfully scrape the application.

### Grafana

Grafana connects to Prometheus as its data source and displays the collected metrics in a dashboard named `Zoho HA-DR Monitoring`.

Access Grafana at:

`http://localhost:3000`

The configured administrator username is `admin`. The administrator password is stored in the local `.env` file through `GRAFANA_ADMIN_PASSWORD`.

The dashboard contains three panels.

#### 1. API Requests per Second

PromQL query:

```promql
sum(rate(http_requests_total{job="zoho-ha-dr-api"}[1m]))
```

This query calculates the overall HTTP request rate over a one-minute window.

#### 2. API Request Latency — p95

PromQL query:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{job="zoho-ha-dr-api"}[5m])
  )
)
```

This query estimates the 95th-percentile request-processing duration over a five-minute window.

The result indicates the latency below which approximately 95% of the observed requests fall, based on the histogram buckets.

#### 3. HTTP 5xx Errors per Second

PromQL query:

```promql
sum(rate(http_requests_total{job="zoho-ha-dr-api",status=~"5.."}[5m]))
```

This query calculates the rate of HTTP 5xx responses over a five-minute window.

If no server errors occur during the selected interval, Grafana may show no data for this panel. That is not necessarily a monitoring failure.

### Monitoring Limitations

The current monitoring implementation records HTTP request counts, response status codes, and request-processing durations.

It does not yet provide comprehensive storage-region metrics, replication-lag measurements, object-integrity monitoring over time, or guaranteed detection of every infrastructure failure.

Monitoring does not itself execute disaster recovery, replicate missing data, or guarantee uninterrupted availability.

The displayed latency values are observations from the local development environment, not production performance benchmarks.

## 11. Replication and Reconciliation

### Replication

The replication module copies missing objects from Region A to Region B.

Implemented behavior includes:

- Identifying objects missing from the destination.
- Copying missing objects.
- Skipping objects that are already identical.
- Detecting conflicts when the same key contains different data.
- Verifying copied object contents using SHA-256 checksums.
- Reporting failures instead of incorrectly reporting successful replication.

The implementation avoids silently overwriting conflicting destination objects.

### Reconciliation

The reconciliation module compares object inventories between regions.

By default, reconciliation identifies differences without modifying storage.

The `--apply` option enables copying missing objects between regions, subject to the implemented conflict and integrity checks.

The current implementation does not provide complete concurrent-write conflict resolution or deletion propagation.

## 12. Disaster-Recovery Decision Logic

The decision module evaluates the availability of the two storage regions.

| Decision | Meaning |
|---|---|
| `NORMAL_OPERATION` | Both regions are available |
| `REGION_B_UNAVAILABLE` | Region A is available, but Region B is unavailable |
| `REGION_A_FAILURE_REQUIRES_FAILOVER_REVIEW` | Region A is unavailable while Region B is available |
| `BOTH_REGIONS_UNAVAILABLE` | Neither region is available |
| `HEALTH_STATUS_UNKNOWN` | Health information is insufficient or uncertain |

These states distinguish normal operation from degraded operation and recovery scenarios.

A recovery decision does not guarantee that all recent writes have been replicated or that every operation can be safely redirected.

## 13. Application-Level Read Failover

The failover module attempts to retrieve an object from an available storage region.

The current strategy is:

1. Check regional health.
2. Prefer Region A when it is healthy.
3. Attempt to retrieve the requested object.
4. If the read fails, attempt Region B when it is healthy.
5. Return the object and identify the region that served it.
6. Return an error if neither region can provide the object.

The implementation was manually tested using an object replicated to both regions.

When Region A was stopped, the application successfully retrieved the same test object from Region B.

This demonstrates application-level read failover for an object already available in the recovery region. It does not guarantee zero data loss or complete write failover.

## 14. Testing and Validation

Run the automated test suite from the project directory with the Python virtual environment activated:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -v
```

The automated test suite has passed 23 tests in the development environment.

| Test module | Tests | Purpose |
|---|---:|---|
| `test_api.py` | 6 | API behavior and responses |
| `test_dr_decision.py` | 8 | Recovery decision logic |
| `test_failover.py` | 5 | Region selection and failover behavior |
| `test_replicate.py` | 4 | Replication and conflict behavior |
| **Total** | **23** | **Automated test suite** |

The automated tests use mocked dependencies where appropriate. They validate application logic but do not independently prove that the complete system is fault-tolerant.

The Prometheus metrics endpoint has also been checked, and Prometheus has successfully scraped the API target in the development environment.

### Manual Failure Experiment

The following experiment validates object-read failover.

**Step 1: Check recovery status**

```bash
curl -sS http://localhost:8000/recovery/status
```

**Step 2: Retrieve a test object**

```bash
curl -i http://localhost:8000/objects/replication-verification.txt
```

**Step 3: Simulate Region A failure**

```bash
docker compose stop region-a
```

**Step 4: Retrieve the same object again**

```bash
curl -i http://localhost:8000/objects/replication-verification.txt
```

If the object is available in Region B, the application should retrieve it from Region B.

**Step 5: Restore Region A**

```bash
docker compose start region-a
```

**Step 6: Verify recovery**

```bash
curl -sS http://localhost:8000/recovery/status
```

Once both regions are healthy, the expected recovery decision is `NORMAL_OPERATION`.

This experiment demonstrates read failover for a replicated object. It does not establish zero data loss or recovery for every possible operation.

## 15. Operational Safety

The project uses persistent Docker volumes for storage data.

Stop the services without deleting persistent data:

```bash
docker compose stop
```

Start the existing services again:

```bash
docker compose start
```

Rebuild and start services when code or image configuration changes:

```bash
docker compose up -d --build
```

Inspect service status:

```bash
docker compose ps
```

**Warning:** Avoid `docker compose down -v` during normal development. The `-v` option can delete persistent volumes and the data they contain.

Before destructive maintenance, verify volume names and back up important data.

## 16. Current Project Status

The following capabilities have been implemented and tested in the development environment:

- Docker Compose configuration for two MinIO storage regions.
- FastAPI application and API endpoints.
- Regional health checks.
- Disaster-recovery decision logic.
- Object replication with checksum verification.
- Conflict detection that avoids silent overwrites.
- Reconciliation and copying of missing objects.
- Application-level read failover.
- Automated unit and API tests.
- Manual testing of read failover during a controlled Region A outage.
- Prometheus metrics instrumentation for HTTP requests and request-processing duration.
- Prometheus scraping of the FastAPI metrics endpoint.
- Grafana integration with Prometheus.
- A Grafana dashboard containing request-rate, p95-latency, and HTTP 5xx error panels.
- Git-based project management.
- GitHub Actions CI workflow for automated testing, Docker Compose validation, and API image building.
- Automated deployment through a self-hosted GitHub Actions runner that updates and restarts Docker Compose services.

The deployment workflow uses a self-hosted runner. It is automated Compose deployment, not a complete GitOps reconciliation system.

The current implementation is a local prototype. Additional distributed-system guarantees and production hardening remain future work.

## 17. Limitations and Future Improvements

### Limitations

- Both simulated regions run on one physical machine.
- A failure of the entire machine can make both regions unavailable.
- Replication is not guaranteed to be synchronous.
- Recent writes may not yet exist in the recovery region.
- Conflicting concurrent writes are detected but not automatically resolved.
- Deletion propagation is not fully implemented.
- A complete write-failover strategy is not implemented.
- Nginx routing and application-level failover serve different purposes.
- Nginx alone does not resolve differences between the two regions' bucket names.
- The current metrics focus on HTTP activity and do not provide comprehensive storage and replication observability.
- The prototype does not guarantee zero data loss or uninterrupted availability under every failure scenario.

### Future Improvements

- Implement and test a complete write-failover strategy.
- Define a consistent conflict-resolution policy.
- Improve replication scheduling, retries, and recovery monitoring.
- Add structured logging.
- Expand metrics to cover storage-region health, replication success and failure, and replication lag.
- Automate integration tests for failure and recovery scenarios.
- Document backup and restoration procedures.
- Expand the existing GitHub Actions pipeline with automated integration tests and additional deployment validation.
- Deploy the regions on separate physical machines or cloud environments.
- Measure recovery time objective (RTO) and recovery point objective (RPO) under defined test conditions.

## Conclusion

This project demonstrates core concepts of multi-region object storage, health monitoring, data replication, disaster-recovery decisions, application-level read failover, and application monitoring using Docker, MinIO, Python, FastAPI, Nginx, Prometheus, and Grafana.

It provides a foundation for studying high availability and disaster recovery while documenting the limitations of a local simulation.