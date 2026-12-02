# -*- coding: utf-8 -*-
"""
Bot Scheduler & Manager

Manages registration of all available bots and scheduling/execution.
"""

from typing import Dict, Type, Optional, List
from app.bots.base_bot import BaseBot, BotTask, TaskStatus, _now
from app.bots.import_excel_bot import ImportExcelBot
from app.bots.sync_gis_bot import SyncGISBot
from app.bots.generate_report_bot import GenerateReportBot
from app.bots.notify_worker_bot import NotifyWorkerBot
from app.bots.export_documents_bot import ExportDocumentsBot
import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4


class BotRegistry:
    """Registry of all available bots."""
    
    def __init__(self):
        self._bots: Dict[str, Type[BaseBot]] = {}
        self._register_builtin_bots()
    
    def _register_builtin_bots(self):
        """Register built-in bots."""
        self.register("ImportExcel", ImportExcelBot)
        self.register("SyncGIS", SyncGISBot)
        self.register("GenerateReport", GenerateReportBot)
        self.register("NotifyWorker", NotifyWorkerBot)
        self.register("ExportDocuments", ExportDocumentsBot)
    
    def register(self, name: str, bot_class: Type[BaseBot]):
        """Register a new bot type."""
        if not issubclass(bot_class, BaseBot):
            raise TypeError(f"{bot_class} must extend BaseBot")
        self._bots[name] = bot_class
    
    def get(self, name: str) -> Optional[Type[BaseBot]]:
        """Get bot class by name."""
        return self._bots.get(name)
    
    def list_all(self) -> List[Dict[str, str]]:
        """List all registered bots with metadata."""
        result = []
        for name, bot_class in self._bots.items():
            result.append({
                "name": name,
                "description": bot_class.BOT_DESCRIPTION,
                "version": bot_class.BOT_VERSION,
                "schedule_type": bot_class.SCHEDULE_TYPE or "manual",
                "schedule_pattern": bot_class.SCHEDULE_PATTERN or "none"
            })
        return sorted(result, key=lambda x: x["name"])


class TaskDatabase:
    """Simple file-based task database (for local development)."""
    
    def __init__(self, db_dir: str = ".bot_tasks"):
        self.db_dir = Path(db_dir)
        self.db_dir.mkdir(exist_ok=True)
    
    def save_task(self, task: BotTask):
        """Save task to file."""
        file_path = self.db_dir / f"{task.id}.json"
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(task.to_dict(), f, indent=2, ensure_ascii=False)
    
    def get_task(self, task_id: str) -> Optional[BotTask]:
        """Retrieve task from file."""
        file_path = self.db_dir / f"{task_id}.json"
        if not file_path.exists():
            return None
        
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        # Convert back to BotTask
        task = BotTask(
            id=data["id"],
            bot_name=data["bot_name"],
            status=TaskStatus(data["status"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            started_at=datetime.fromisoformat(data["started_at"]) if data.get("started_at") else None,
            completed_at=datetime.fromisoformat(data["completed_at"]) if data.get("completed_at") else None,
            progress=data.get("progress", 0),
            logs=data.get("logs", []),
            params=data.get("params", {}),
            output=data.get("output", {}),
            error_message=data.get("error_message"),
            error_traceback=data.get("error_traceback")
        )
        return task
    
    def update_task(self, task_id: str, updates: Dict):
        """Update specific fields in a task (safe, only allowed fields)."""
        task = self.get_task(task_id)
        if task:
            # Whitelist of safe fields to update
            allowed_fields = {
                "status", "progress", "logs", "output",
                "error_message", "error_traceback", "completed_at"
            }
            for key, value in updates.items():
                if key in allowed_fields and hasattr(task, key):
                    setattr(task, key, value)
            self.save_task(task)
    
    def list_tasks(self, status: Optional[str] = None, limit: int = 50) -> List[BotTask]:
        """List tasks, optionally filtered by status."""
        tasks = []
        
        for file_path in sorted(self.db_dir.glob("*.json"), reverse=True)[:limit]:
            task = self.get_task(file_path.stem)
            if task:
                if status is None or task.status.value == status:
                    tasks.append(task)
        
        return tasks


class BotScheduler:
    """Simple bot scheduler (using APScheduler in production)."""
    
    def __init__(self, registry: BotRegistry, task_db: TaskDatabase):
        self.registry = registry
        self.task_db = task_db
        self._schedules: Dict[str, Dict] = {}
    
    def add_schedule(self, schedule_id: str, bot_name: str, trigger_type: str, 
                     trigger_pattern: str, params: Dict) -> str:
        """Add a scheduled task."""
        if not self.registry.get(bot_name):
            raise ValueError(f"Bot '{bot_name}' not found")
        
        self._schedules[schedule_id] = {
            "bot_name": bot_name,
            "trigger_type": trigger_type,
            "trigger_pattern": trigger_pattern,
            "params": params,
            "created_at": _now().isoformat(),
            "enabled": True
        }
        
        return schedule_id
    
    def list_schedules(self) -> List[Dict]:
        """List all schedules."""
        return list(self._schedules.values())
    
    def remove_schedule(self, schedule_id: str):
        """Remove a schedule."""
        if schedule_id in self._schedules:
            del self._schedules[schedule_id]


class BotExecutor:
    """Executes bot tasks."""
    
    def __init__(self, registry: BotRegistry, task_db: TaskDatabase, db_connection=None):
        self.registry = registry
        self.task_db = task_db
        self.db_connection = db_connection
    
    def execute(self, bot_name: str, params: Dict, task_id: str = None) -> BotTask:
        """Execute a bot task."""
        bot_class = self.registry.get(bot_name)
        if not bot_class:
            raise ValueError(f"Bot '{bot_name}' not found")
        
        # Create task instance
        bot = bot_class(task_id or f"task-{bot_name}-{uuid4()}", params)
        bot.set_db_connection(self.db_connection)
        
        # Run it
        task = bot.run()
        
        # Save result
        self.task_db.save_task(task)
        
        return task


if __name__ == "__main__":
    # Example usage
    print("🤖 Lesovod Bot Framework")
    print("=" * 60)
    
    # Initialize
    registry = BotRegistry()
    task_db = TaskDatabase()
    executor = BotExecutor(registry, task_db)
    
    # List available bots
    print("\n📋 Available Bots:")
    for bot_info in registry.list_all():
        print(f"  • {bot_info['name']:20} - {bot_info['description']}")
        print(f"    Schedule: {bot_info['schedule_type']} / {bot_info['schedule_pattern']}")
    
    # Execute ImportExcelBot (example)
    print("\n▶️  Executing ImportExcelBot...")
    try:
        task = executor.execute(
            "ImportExcel",
            {
                "file_path": "C:\\Users\\Влад\\Documents\\Болбасовское.xls",
                "sheet_name": "Делянки"
            }
        )
        print(f"\n✅ Task completed: {task.id}")
        print(f"   Status: {task.status.value}")
        print(f"   Progress: {task.progress * 100:.0f}%")
        print(f"   Output: {task.output}")
    except FileNotFoundError:
        print("⚠️  Example file not found. That's OK for this demo.")
    except Exception as e:
        print(f"❌ Error: {str(e)}")
    
    # List tasks
    print("\n📊 Recent Tasks:")
    for task_info in task_db.list_tasks(limit=5):
        print(f"  • {task_info.id}")
        print(f"    Bot: {task_info.bot_name}")
        print(f"    Status: {task_info.status.value}")
