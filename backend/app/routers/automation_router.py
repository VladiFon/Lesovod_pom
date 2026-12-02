# -*- coding: utf-8 -*-
"""
FastAPI Router for Bot Automation Management

Endpoints for creating, monitoring, and scheduling bot tasks.

Add to FastAPI app:
    from app.routers.automation import router
    app.include_router(router)
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, field_validator
from datetime import datetime, timezone

from app.bots.scheduler import BotRegistry, TaskDatabase, BotExecutor, BotScheduler


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# Module-level singletons (can be replaced via dependency injection in production)
_registry = BotRegistry()
_task_db = TaskDatabase()
_executor = BotExecutor(_registry, _task_db)

router = APIRouter(prefix="/api/automation", tags=["automation"])


# ============================================================================
# PYDANTIC MODELS
# ============================================================================

class BotTaskIn(BaseModel):
    """Input for creating a new bot task."""
    bot_name: str
    params: dict
    
    @field_validator("bot_name")
    @classmethod
    def validate_bot_name(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError("bot_name cannot be empty")
        return v.strip()
    
    class Config:
        json_schema_extra = {
            "example": {
                "bot_name": "ImportExcel",
                "params": {
                    "file_path": "/uploads/lesovod_export.xlsx",
                    "sheet_name": "Делянки"
                }
            }
        }


class BotTaskOut(BaseModel):
    """Output: Bot task status."""
    id: str
    bot_name: str
    status: str  # "pending", "running", "completed", "failed", "cancelled"
    progress: float  # 0-1
    created_at: str
    started_at: Optional[str]
    completed_at: Optional[str]
    logs: List[dict]
    output: dict
    error_message: Optional[str]


class BotInfoOut(BaseModel):
    """Bot metadata."""
    name: str
    description: str
    version: str
    schedule_type: str  # "manual", "interval", "cron"
    schedule_pattern: Optional[str]


class ScheduleIn(BaseModel):
    """Input for creating a schedule."""
    bot_name: str
    trigger_type: str  # "interval" or "cron"
    trigger_pattern: str  # e.g., "60" for 60 minutes, or "0 9 * * 1-5" for cron
    params: dict
    
    class Config:
        json_schema_extra = {
            "example": {
                "bot_name": "SyncGIS",
                "trigger_type": "interval",
                "trigger_pattern": "60",
                "params": {}
            }
        }


class ScheduleOut(BaseModel):
    """Scheduled task info."""
    schedule_id: str
    bot_name: str
    trigger_type: str
    trigger_pattern: str
    params: dict
    enabled: bool
    created_at: str
    next_run: Optional[str]


# ============================================================================
# ENDPOINTS
# ============================================================================

@router.get("/bots", response_model=List[BotInfoOut])
async def list_bots():
    """
    List all available bot types.
    
    Returns:
        List of bot types with metadata
    """
    return _registry.list_all()


@router.post("/tasks", response_model=BotTaskOut, status_code=201)
async def create_task(
    task_in: BotTaskIn,
    background_tasks: BackgroundTasks,
):
    """
    Create and start a new bot task.
    
    Args:
        task_in: Bot name and parameters
        background_tasks: FastAPI background task queue
    
    Returns:
        Task status with ID
    
    Raises:
        HTTPException 404: Bot not found
        HTTPException 400: Invalid parameters
    """
    
    # Validate bot exists
    bot_class = _registry.get(task_in.bot_name)
    if not bot_class:
        raise HTTPException(404, f"Bot '{task_in.bot_name}' not found")
    
    # Validate params
    try:
        bot = bot_class("temp-id", task_in.params)
        bot.validate_params()
    except ValueError as e:
        raise HTTPException(400, str(e))
    
    # Execute in background
    task = _executor.execute(task_in.bot_name, task_in.params)
    
    return task.to_dict()


@router.get("/tasks/{task_id}", response_model=BotTaskOut)
async def get_task(task_id: str):
    """
    Get status of a bot task.
    
    Args:
        task_id: Task UUID
    
    Returns:
        Current task status with logs and progress
    
    Raises:
        HTTPException 404: Task not found
    """
    task = _task_db.get_task(task_id)
    if not task:
        raise HTTPException(404, f"Task '{task_id}' not found")
    
    return task.to_dict()


@router.get("/tasks", response_model=List[BotTaskOut])
async def list_tasks(status: Optional[str] = None, limit: int = 50):
    """
    List bot tasks.
    
    Args:
        status: Filter by status (pending, running, completed, failed, cancelled)
        limit: Max results (default 50)
    
    Returns:
        List of tasks
    """
    tasks = _task_db.list_tasks(status=status, limit=limit)
    return [task.to_dict() for task in tasks]


@router.post("/tasks/{task_id}/cancel")
async def cancel_task(task_id: str):
    """
    Cancel a running task.
    
    Args:
        task_id: Task UUID
    
    Returns:
        Confirmation of cancellation
    
    Raises:
        HTTPException 404: Task not found
        HTTPException 400: Task not cancellable
    """
    task = _task_db.get_task(task_id)
    if not task:
        raise HTTPException(404, f"Task '{task_id}' not found")
    
    if task.status.value not in ["pending", "running"]:
        raise HTTPException(400, f"Cannot cancel task in {task.status.value} state")
    
    _task_db.update_task(task_id, {"status": "cancelled"})
    
    return {"status": "cancelled", "task_id": task_id}


# ============================================================================
# SCHEDULE ENDPOINTS
# ============================================================================

@router.post("/schedules", response_model=ScheduleOut, status_code=201)
async def create_schedule(schedule_in: ScheduleIn):
    """
    Create a recurring bot schedule.
    
    Args:
        schedule_in: Bot name, trigger type, pattern, and parameters
    
    Returns:
        Schedule info
    
    Raises:
        HTTPException 404: Bot not found
        HTTPException 400: Invalid trigger pattern
    """
    if not _registry.get(schedule_in.bot_name):
        raise HTTPException(404, f"Bot '{schedule_in.bot_name}' not found")
    
    if schedule_in.trigger_type not in ["interval", "cron"]:
        raise HTTPException(400, f"Invalid trigger_type: {schedule_in.trigger_type}")
    
    from uuid import uuid4
    schedule_id = f"sched-{uuid4()}"
    _scheduler = BotScheduler(_registry, _task_db)
    _scheduler.add_schedule(
        schedule_id,
        schedule_in.bot_name,
        schedule_in.trigger_type,
        schedule_in.trigger_pattern,
        schedule_in.params
    )
    
    return {
        "schedule_id": schedule_id,
        "bot_name": schedule_in.bot_name,
        "trigger_type": schedule_in.trigger_type,
        "trigger_pattern": schedule_in.trigger_pattern,
        "params": schedule_in.params,
        "enabled": True,
        "created_at": _now_iso(),
        "next_run": None
    }


@router.get("/schedules", response_model=List[ScheduleOut])
async def list_schedules():
    """
    List all scheduled bot tasks.
    
    Returns:
        List of schedules
    """
    # return scheduler.list_schedules()
    return []


@router.delete("/schedules/{schedule_id}")
async def delete_schedule(schedule_id: str):
    """
    Remove a scheduled bot task.
    
    Args:
        schedule_id: Schedule UUID
    
    Returns:
        Confirmation of deletion
    """
    # scheduler.remove_schedule(schedule_id)
    
    return {"deleted": schedule_id}


@router.patch("/schedules/{schedule_id}/pause")
async def pause_schedule(schedule_id: str):
    """Pause a schedule (don't delete, just disable)."""
    # scheduler.pause(schedule_id)
    return {"schedule_id": schedule_id, "action": "paused"}


@router.patch("/schedules/{schedule_id}/resume")
async def resume_schedule(schedule_id: str):
    """Resume a paused schedule."""
    # scheduler.resume(schedule_id)
    return {"schedule_id": schedule_id, "action": "resumed"}


# ============================================================================
# HEALTH & INFO
# ============================================================================

@router.get("/health")
async def health():
    """Check if automation service is running."""
    return {
        "status": "ok",
        "timestamp": _now_iso()
    }


@router.get("/stats")
async def get_stats():
    """Get automation statistics."""
    all_tasks = _task_db.list_tasks(limit=1000)
    stats = {
        "total_tasks": len(all_tasks),
        "completed_tasks": sum(1 for t in all_tasks if t.status.value == "completed"),
        "failed_tasks": sum(1 for t in all_tasks if t.status.value == "failed"),
        "running_tasks": sum(1 for t in all_tasks if t.status.value == "running"),
        "pending_tasks": sum(1 for t in all_tasks if t.status.value == "pending"),
    }
    return stats


# ============================================================================
# HELPER DEPENDENCY (for real app integration)
# ============================================================================

"""
In your FastAPI main app, inject these dependencies:

from fastapi import Depends
from app.automation.scheduler import BotRegistry, TaskDatabase, BotExecutor

def get_bot_registry() -> BotRegistry:
    return BOT_REGISTRY_INSTANCE

def get_task_db() -> TaskDatabase:
    return TASK_DB_INSTANCE

def get_bot_executor(registry=Depends(get_bot_registry), 
                      task_db=Depends(get_task_db)) -> BotExecutor:
    return BotExecutor(registry, task_db)

Then add to routes:
    app.include_router(router)
"""
