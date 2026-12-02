# -*- coding: utf-8 -*-
"""
Base Bot Class for Lesovod Automation Framework

This is the foundation for all bots. Every automation task extends this class.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4
import traceback


def _now() -> datetime:
    """Return current UTC time as timezone-aware datetime."""
    return datetime.now(timezone.utc)


class TaskStatus(str, Enum):
    """Task execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class BotTask:
    """Represents one execution of a bot task."""
    id: str = field(default_factory=lambda: str(uuid4()))
    bot_name: str = ""
    status: TaskStatus = TaskStatus.PENDING
    created_at: datetime = field(default_factory=_now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Progress: 0-1 (0% to 100%)
    progress: float = 0.0
    
    # Logs
    logs: List[Dict[str, Any]] = field(default_factory=list)
    
    # Input parameters
    params: Dict[str, Any] = field(default_factory=dict)
    
    # Output (varies by bot type)
    output: Dict[str, Any] = field(default_factory=dict)
    
    # Error info
    error_message: Optional[str] = None
    error_traceback: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        d = asdict(self)
        d['status'] = self.status.value
        d['created_at'] = self.created_at.isoformat()
        if self.started_at:
            d['started_at'] = self.started_at.isoformat()
        if self.completed_at:
            d['completed_at'] = self.completed_at.isoformat()
        return d


class BaseBot(ABC):
    """Abstract base class for all automation bots."""
    
    BOT_NAME = "GenericBot"
    BOT_DESCRIPTION = "Generic bot with no specific purpose"
    BOT_VERSION = "1.0"
    
    # Schedule pattern: "interval", "cron", or None for manual
    SCHEDULE_TYPE = None  # or "interval" / "cron"
    SCHEDULE_PATTERN = None  # e.g., "0 9 * * 1-5" (daily at 9 AM Mon-Fri)
    
    def __init__(self, task_id: str, params: Dict[str, Any]):
        self.task_id = task_id
        self.params = params
        self.task = BotTask(
            id=task_id, 
            bot_name=self.BOT_NAME, 
            params=params
        )
        self._db_conn = None
    
    def set_db_connection(self, conn):
        """Inject database connection."""
        self._db_conn = conn
    
    def log(self, message: str, level: str = "info"):
        """Log message with timestamp."""
        self.task.logs.append({
            "timestamp": _now().isoformat(),
            "level": level,
            "message": message
        })
        print(f"[{self.BOT_NAME}] [{level.upper()}] {message}")
    
    def set_progress(self, progress: float):
        """Update progress (0-1)."""
        self.task.progress = max(0, min(1, progress))
    
    @abstractmethod
    def validate_params(self) -> bool:
        """
        Check if parameters are valid. 
        
        Must:
        - Return True if valid
        - Raise ValueError if invalid (will be caught and reported)
        """
        pass
    
    @abstractmethod
    def execute(self) -> Dict[str, Any]:
        """
        Main bot logic. Must:
        - Return dict with output data
        - Raise exception on failure
        - Call self.log() for status updates
        - Call self.set_progress() for progress updates
        
        Returns:
            Dict containing output data (varies by bot type)
        """
        pass
    
    def run(self) -> BotTask:
        """Execute bot task with error handling."""
        try:
            self.task.status = TaskStatus.RUNNING
            self.task.started_at = _now()
            self.log(f"Starting bot execution")
            
            # Validate parameters
            self.log(f"Validating parameters...")
            self.validate_params()
            
            # Execute main logic
            self.log(f"Executing...")
            self.task.output = self.execute()
            
            # Success
            self.task.status = TaskStatus.COMPLETED
            self.task.completed_at = _now()
            self.log(f"Completed successfully")
            
        except Exception as e:
            self.task.status = TaskStatus.FAILED
            self.task.completed_at = _now()
            self.task.error_message = str(e)
            self.task.error_traceback = traceback.format_exc()
            self.log(f"Failed: {str(e)}", level="error")
        
        return self.task


if __name__ == "__main__":
    # Example of a simple test bot
    class TestBot(BaseBot):
        BOT_NAME = "TestBot"
        BOT_DESCRIPTION = "Simple test bot"
        
        def validate_params(self) -> bool:
            if "count" not in self.params:
                raise ValueError("Missing 'count' parameter")
            return True
        
        def execute(self) -> Dict[str, Any]:
            count = self.params["count"]
            for i in range(count):
                self.log(f"Processing item {i+1}/{count}")
                self.set_progress((i + 1) / count)
            return {"processed": count}
    
    # Test it
    bot = TestBot("test-123", {"count": 5})
    task = bot.run()
    print(f"\nTask result: {task.to_dict()}")
