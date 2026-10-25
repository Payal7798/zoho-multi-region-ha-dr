
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from botocore.exceptions import BotoCoreError, ClientError

from health_check import check_all_regions
from dr_decision import decide_recovery_action
from failover import get_object_with_failover


app = FastAPI(
    title="Multi-Region High Availability API",
    description=(
        "API for monitoring regional health, reporting disaster "
        "recovery decisions, and retrieving objects with read failover."
    ),
    version="1.1.0",
)


@app.get("/")
def root():
    """Return basic project information."""
    return {
        "project": "Local Multi-Region Highly Available Data Platform",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
def application_health():
    """Check whether the API process is responding."""
    return {
        "status": "healthy",
        "service": "regional-health-api",
    }


@app.get("/regions")
def get_regions():
    """Return the current health status of both regions."""
    try:
        results = check_all_regions()

        return {
            "regions": results,
        }

    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"Could not determine regional health: {error}",
        ) from error


@app.get("/recovery/status")
def get_recovery_status():
    """Return the recovery recommendation based on regional health."""
    try:
        results = check_all_regions()
        decision = decide_recovery_action(results)

        return {
            "regions": results,
            "decision": decision,
        }

    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"Could not determine recovery status: {error}",
        ) from error


@app.get("/objects/{object_key}")
def read_object(object_key: str):
    """
    Retrieve an object using regional read failover.

    Returns the object bytes and region information in response headers.
    """
    try:
        result = get_object_with_failover(object_key)

        return Response(
            content=result["data"],
            media_type="application/octet-stream",
            headers={
                "X-Storage-Region": result["region"],
                "X-Storage-Bucket": result["bucket"],
                "X-Object-Key": result["key"],
            },
        )

    except (ClientError, BotoCoreError, OSError, RuntimeError) as error:
        raise HTTPException(
            status_code=503,
            detail=f"Object retrieval failed: {error}",
        ) from error
