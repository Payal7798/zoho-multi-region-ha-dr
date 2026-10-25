# Local Multi-Region Highly Available Data Platform

A Docker-based prototype demonstrating multi-region object storage, health monitoring, read failover, data replication, reconciliation, and automated testing.

The project simulates two independent storage regions on a single Linux machine to explore high availability and disaster recovery.

## 1. Problem Statement

Applications that depend on storage in a single region may become unavailable when that region fails. A secondary region can improve service availability, provided the application can detect failures, access the secondary region, and maintain sufficiently consistent data.

This project explores these mechanisms using containerized storage services, a FastAPI application, health checks, and controlled failure experiments.

## 2. Objectives

- Simulate two storage regions using Docker Compose.
- Provide S3-compatible object storage with MinIO.
- Monitor regional health and report recovery decisions.
- Replicate objects between regions and verify their integrity.
- Detect conflicting objects without silently overwriting them.
- Reconcile missing objects between regions.
- Implement application-level read failover.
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
| Environment variables and `.env` | Local configuration |
| Python `unittest` and mocks | Automated testing |
| Git | Version control |
| GitHub Actions | Potential future automation |

## 4. Architecture

The prototype consists of four Docker Compose services.

| Component | Purpose | Local access |
|---|---|---|
| Region A | Primary MinIO object store | `localhost:9000` |
| Region B | Secondary MinIO object store | `localhost:9010` |
| Nginx | Reverse proxy that forwards client requests to FastAPI | `localhost:8080` |
| FastAPI | Health monitoring, recovery decisions, and application-level object retrieval with read failover | `localhost:8000` |

Each MinIO region uses its own persistent Docker volume.

- Region A volume: `region_a_data`
- Region B volume: `region_b_data`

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

Set restrictive file permissions:

```bash
chmod 600 .env
```

Verify that `.env` is listed in `.gitignore`.

Never publish access keys, secret keys, or other credentials in screenshots or repository files.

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

## 9. API Endpoints

The FastAPI application exposes these endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Returns the application root response |
| GET | `/health` | Checks application health |
| GET | `/regions` | Reports regional health information |
| GET | `/recovery/status` | Reports region availability and recovery decision |
| GET | `/objects/{object_key}` | Retrieves an object using application-level read failover |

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

## 10. Replication and Reconciliation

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

## 11. Disaster-Recovery Decision Logic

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

## 12. Application-Level Read Failover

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

## 13. Testing and Validation

Run the automated test suite from the project directory with the Python virtual environment activated:

```bash
python -m unittest discover -s tests -v
```

The current automated test suite has passed 23 tests in the development environment.

| Test module | Tests | Purpose |
|---|---:|---|
| `test_api.py` | 6 | API behavior and responses |
| `test_dr_decision.py` | 8 | Recovery decision logic |
| `test_failover.py` | 5 | Region selection and failover behavior |
| `test_replicate.py` | 4 | Replication and conflict behavior |
| **Total** | **23** | **Automated test suite** |

The automated tests use mocked dependencies where appropriate. They validate application logic but do not independently prove that the complete system is fault-tolerant.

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

With both regions available and the object present in Region A, the application should return the object from Region A.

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

## 14. Operational Safety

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

## 15. Current Project Status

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
- Git-based project management.

The current implementation is a local prototype. Additional distributed-system guarantees and production hardening remain future work.

## 16. Limitations and Future Improvements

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
- The prototype does not guarantee zero data loss or uninterrupted availability under every failure scenario.

### Future Improvements

- Implement and test a complete write-failover strategy.
- Define a consistent conflict-resolution policy.
- Improve replication scheduling, retries, and recovery monitoring.
- Add structured logging and metrics.
- Automate integration tests for failure and recovery scenarios.
- Document backup and restoration procedures.
- Introduce continuous integration through GitHub Actions.
- Deploy the regions on separate physical machines or cloud environments.
- Measure recovery time objective (RTO) and recovery point objective (RPO) under defined test conditions.

## Conclusion

This project demonstrates core concepts of multi-region object storage, health monitoring, data replication, disaster-recovery decisions, and application-level read failover using Docker, MinIO, Python, FastAPI, and Nginx.

It provides a foundation for studying high availability and disaster recovery while documenting the limitations of a local simulation.
