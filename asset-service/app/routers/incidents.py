from fastapi import APIRouter, Depends

from .. import schemas
from ..security import require_api_key
from ..services import incident_client

router = APIRouter(
    prefix="/api/v1/incidents",
    tags=["Incidents"],
    dependencies=[Depends(require_api_key)],
)


@router.get("/open", response_model=list[schemas.LinkedIncident])
def list_open_incidents() -> list[dict]:
    return incident_client.get_linked_open_incidents()
