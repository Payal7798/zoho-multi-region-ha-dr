# Local Multi-Region Highly Available Data Platform

A Docker-based prototype exploring multi-region storage, high availability,
automated disaster recovery, chaos engineering, and Git-driven deployment.

## Problem Statement

A service hosted in a single region may become unavailable when that region
experiences a failure. This project explores how a second region, data
replication, health checks, and failover can improve service availability
and recovery.

## Project Objectives

- Simulate two isolated regions on a Linux machine.
- Implement object storage and cross-region replication.
- Develop an application that accesses the storage services.
- Implement and test a defined failover strategy.
- Measure recovery behavior and document data consistency.
- Perform controlled failure experiments.
- Manage infrastructure configuration through Git.
- Automate appropriate testing and deployment tasks.

## Planned Architecture

- Docker Engine and Docker Compose
- FastAPI application
- MinIO object storage
- Nginx reverse proxy
- Health checks and failover logic
- GitHub Actions for automation, where appropriate

## Project Status

Initial repository setup is in progress.

Features will be marked complete only after implementation and testing.

## Development Environment

- Operating system: Ubuntu Linux
- Container runtime: Docker Engine
- Version control: Git and GitHub

## Limitations

The initial prototype runs both simulated regions on one physical machine.
It cannot protect against failure of the entire machine.

## Documentation

Architecture, implementation instructions, test results, and recovery
procedures will be documented as development progresses.
