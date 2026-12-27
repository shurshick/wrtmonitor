from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from ..api.fleet import DeviceAssign, DeviceGroupCreate, assign_devices, create_group
from ..config import Settings
from ..db import get_db
from ..models import DeviceGroup, Device
from ..services.auth import settings
from ..services.devices import get_user_device_or_404
from .csrf import generate_csrf_token, require_web_csrf
from .dependencies import require_web_user
from .route_shared import templates

router = APIRouter(tags=["web-fleet"])


@router.get("/fleet", response_class=HTMLResponse)
async def fleet_dashboard(
    request: Request,
    db: Session = Depends(get_db),
    user=Depends(require_web_user),
    config: Settings = Depends(settings),
):
    groups = db.query(DeviceGroup).order_by(DeviceGroup.name).all()
    devices = (
        db.query(Device)
        .filter(Device.status != "disabled")
        .order_by(Device.hostname)
        .all()
    )

    return templates.TemplateResponse(
        request,
        "fleet.html",
        {
            "groups": groups,
            "devices": devices,
            "current_user": user,
            "csrf_token": generate_csrf_token(
                request.cookies["wrtmonitor_session"], config.jwt_secret
            ),
        },
    )


@router.post("/fleet/groups")
def save_group(
    request: Request,
    csrf_token: str = Form(...),
    name: str = Form(""),
    description: str = Form(""),
    group_id: UUID | None = Form(None),
    device_ids: list[UUID] = Form(default=[]),
    db: Session = Depends(get_db),
    user=Depends(require_web_user),
    config: Settings = Depends(settings),
):
    require_web_csrf(request.cookies.get("wrtmonitor_session"), csrf_token, config)
    if group_id:
        if not device_ids:
            raise HTTPException(400, "Выберите роутеры")
        for device_id in device_ids:
            get_user_device_or_404(db, user, device_id)
        assign_devices(group_id, DeviceAssign(device_ids=device_ids), db, user)
    else:
        if not name.strip():
            raise HTTPException(400, "Укажите название группы")
        create_group(
            DeviceGroupCreate(name=name.strip(), description=description), db, user
        )
    return RedirectResponse("/fleet", status_code=303)
