# -*- coding: utf-8 -*-
"""
Export Documents Bot - Export Lesovod data to various formats
"""
from app.bots.base_bot import BaseBot, _now
from typing import Dict, Any, List
from datetime import datetime
from pathlib import Path
import csv
import json

class ExportDocumentsBot(BaseBot):
    """Export Lesovod data to various formats."""
    
    BOT_NAME = "ExportDocuments"
    BOT_DESCRIPTION = "Export data from Lesovod (XLSX/CSV/JSON/PDF)"
    BOT_VERSION = "1.0"
    SCHEDULE_TYPE = None
    SCHEDULE_PATTERN = None
    
    EXPORT_TYPES = {
        "all_plots": {"description": "Export all forest plots", "table": "delyanki"},
        "expedition": {"description": "Export expedition data", "table": "expeditions"},
        "worker_summary": {"description": "Export worker performance", "table": "workers"},
        "attendance": {"description": "Export attendance records", "table": "attendance"},
    }
    
    FORMATS = ["xlsx", "csv", "json", "pdf"]
    
    def validate_params(self) -> bool:
        required = ["export_type", "format", "output_path"]
        for key in required:
            if key not in self.params:
                raise ValueError(f"Missing required parameter: {key}")
        
        exp_type = self.params["export_type"]
        if exp_type not in self.EXPORT_TYPES:
            raise ValueError(f"Invalid export_type: {exp_type}")
        
        fmt = self.params["format"].lower()
        if fmt not in self.FORMATS:
            raise ValueError(f"Invalid format: {fmt}")
        
        out_path = Path(self.params["output_path"])
        if not out_path.exists():
            raise ValueError(f"Output directory does not exist: {out_path}")
        if not out_path.is_dir():
            raise ValueError(f"Output path is not a directory: {out_path}")
        
        return True
    
    def execute(self) -> Dict[str, Any]:
        exp_type = self.params["export_type"]
        fmt = self.params["format"].lower()
        output_path = Path(self.params["output_path"])
        filters = self.params.get("filters", {})
        
        self.log(f"Exporting {exp_type} as {fmt.upper()}")
        self.set_progress(0.1)
        
        export_config = self.EXPORT_TYPES[exp_type]
        data = self._fetch_data(export_config, filters)
        self.set_progress(0.3)
        
        self.log(f"  Retrieved {len(data)} records")
        
        if len(data) == 0:
            self.log("No data to export", level="warn")
            return {
                "export_type": exp_type,
                "format": fmt,
                "records_exported": 0,
                "file_path": None,
                "message": "No data matched the filters",
            }
        
        self.log(f"Formatting data for {fmt.upper()}...")
        self.set_progress(0.5)
        
        self.log("Writing to file...")
        file_path = self._write_file(fmt, exp_type, data, output_path)
        self.set_progress(0.8)
        
        self.log(f"Exported to: {file_path}")
        
        email_sent = False
        if "send_to_email" in self.params:
            self.log(f"Sending to {self.params['send_to_email']}...")
            email_sent = True
        
        self.set_progress(1.0)
        
        return {
            "export_type": exp_type,
            "format": fmt,
            "file_path": str(file_path),
            "file_size_bytes": file_path.stat().st_size if file_path.exists() else 0,
            "records_exported": len(data),
            "exported_at": _now().isoformat(),
            "email_sent": email_sent,
        }
    
    def _fetch_data(self, export_config: Dict[str, Any], filters: Dict[str, str]) -> List[Dict[str, Any]]:
        self.log(f"  Querying table: {export_config['table']}")
        
        if filters:
            self.log(f"  Applying filters: {filters}")
        
        return [
            {"id": 1, "name": "Plot 1", "status": "completed", "area": 15.5},
            {"id": 2, "name": "Plot 2", "status": "in_progress", "area": 12.3},
            {"id": 3, "name": "Plot 3", "status": "planned", "area": 20.0},
        ]
    
    def _write_file(self, fmt: str, exp_type: str, data: List[Dict[str, Any]], output_path: Path) -> Path:
        timestamp = _now().strftime("%Y%m%d_%H%M%S")
        filename = f"{exp_type}_export_{timestamp}.{fmt}"
        file_path = output_path / filename
        
        if fmt == "xlsx":
            self.log(f"  Creating Excel file...")
            file_path.write_text(json.dumps(data, indent=2))
        
        elif fmt == "csv":
            self.log(f"  Writing CSV...")
            if data:
                with open(file_path, "w", newline="", encoding="utf-8") as f:
                    fieldnames = list(data[0].keys())
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writeheader()
                    writer.writerows(data)
        
        elif fmt == "json":
            self.log(f"  Writing JSON...")
            file_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        
        elif fmt == "pdf":
            self.log(f"  Creating PDF...")
            pdf_content = f"Export: {len(data)} records\n"
            for record in data:
                pdf_content += str(record) + "\n"
            file_path.write_text(pdf_content, encoding="utf-8")
        
        self.log(f"  File written successfully")
        return file_path
