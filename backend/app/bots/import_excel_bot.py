# -*- coding: utf-8 -*-
"""
ImportExcelBot: Auto-import plots from Excel files

This bot reads an Excel file (.xlsx) and imports plot data (делянки) into 
the Lesovod database automatically.

Typical schedule: Once per day at 8 AM (before work starts)
"""

import sys
from pathlib import Path
from typing import Dict, Any, Optional

try:
    from openpyxl import load_workbook
except ImportError:
    print("⚠️ openpyxl not installed. Install with: pip install openpyxl")
    sys.exit(1)

from app.bots.base_bot import BaseBot


class ImportExcelBot(BaseBot):
    """Import plots from Excel file into database."""
    
    BOT_NAME = "ImportExcel"
    BOT_DESCRIPTION = "Import plots and work data from Excel file"
    BOT_VERSION = "1.0"
    
    # Schedule: Every weekday at 8 AM
    SCHEDULE_TYPE = "cron"
    SCHEDULE_PATTERN = "0 8 * * 1-5"  # Mon-Fri at 8:00 AM
    
    def validate_params(self) -> bool:
        """Validate required parameters."""
        required = ["file_path"]
        for key in required:
            if key not in self.params:
                raise ValueError(f"Missing required parameter: {key}")
        
        file_path = Path(self.params["file_path"])
        if not file_path.exists():
            raise ValueError(f"File not found: {file_path}")
        
        if not file_path.suffix.lower() in ['.xlsx', '.xls']:
            raise ValueError(f"File must be Excel (.xlsx/.xls): {file_path}")
        
        return True
    
    def execute(self) -> Dict[str, Any]:
        """
        Import plots from Excel file.
        
        Expected columns in Excel:
        - A: Nomer_lesoseki (лесосека №)
        - B: Nomer_billet (билет №)
        - C: Status (В работе / Дорублена / etc)
        - D: Area_ha (площадь в гектарах)
        - E: Notes (опциональные заметки)
        """
        file_path = Path(self.params["file_path"])
        sheet_name = self.params.get("sheet_name", "Делянки")
        
        self.log(f"Opening Excel file: {file_path}")
        workbook = load_workbook(file_path)
        
        if sheet_name not in workbook.sheetnames:
            raise ValueError(f"Sheet '{sheet_name}' not found in Excel. Available: {workbook.sheetnames}")
        
        sheet = workbook[sheet_name]
        
        # Read all rows (skip header)
        rows = list(sheet.iter_rows(values_only=True))
        total_rows = len(rows) - 1  # Exclude header
        
        if total_rows <= 0:
            self.log("No data rows in Excel file")
            return {
                "file_path": str(file_path),
                "total_rows": 0,
                "imported": 0,
                "skipped": 0,
                "errors": []
            }
        
        self.log(f"Found {total_rows} rows in sheet '{sheet_name}'")
        
        imported_count = 0
        skipped_count = 0
        errors = []
        
        for idx, row in enumerate(rows[1:], 1):  # Skip header row
            self.set_progress(idx / total_rows)
            
            try:
                # Parse columns (handle variable row lengths)
                row_dict = {
                    0: row[0] if len(row) > 0 else None,
                    1: row[1] if len(row) > 1 else None,
                    2: row[2] if len(row) > 2 else None,
                    3: row[3] if len(row) > 3 else None,
                    4: row[4] if len(row) > 4 else None,
                }
                
                # Extract values
                nomer_lesoseki = str(row_dict[0]).strip() if row_dict[0] else None
                nomer_billet = str(row_dict[1]).strip() if row_dict[1] else None
                status = str(row_dict[2]).strip() if row_dict[2] else "В работе"
                
                try:
                    area_ha = float(row_dict[3]) if row_dict[3] else None
                except (ValueError, TypeError):
                    area_ha = None
                
                notes = str(row_dict[4]).strip() if row_dict[4] else None
                
                # Validate minimal requirements
                if not nomer_lesoseki:
                    skipped_count += 1
                    errors.append(f"Row {idx}: Missing 'Nomer_lesoseki'")
                    continue
                
                # Insert into database
                if self._db_conn:
                    self._db_conn.execute("""
                        INSERT OR IGNORE INTO delyanki
                        (nomer_lesoseki, nomer_billet, status, area_ha)
                        VALUES (?, ?, ?, ?)
                    """, (nomer_lesoseki, nomer_billet, status, area_ha))
                
                imported_count += 1
                
                # Log progress every 10 rows
                if idx % 10 == 0:
                    self.log(f"Imported {idx}/{total_rows} rows...")
                
            except Exception as e:
                skipped_count += 1
                errors.append(f"Row {idx}: {str(e)}")
                self.log(f"Row {idx} error: {str(e)}", level="warn")
        
        # Commit if connected
        if self._db_conn:
            self._db_conn.commit()
        
        self.log(f"Import complete: {imported_count} imported, {skipped_count} skipped")
        
        return {
            "file_path": str(file_path),
            "sheet_name": sheet_name,
            "total_rows": total_rows,
            "imported": imported_count,
            "skipped": skipped_count,
            "errors": errors if errors else None,
            "timestamp": self.task.completed_at.isoformat() if self.task.completed_at else None
        }


if __name__ == "__main__":
    # Example usage (without database connection)
    import json
    
    bot = ImportExcelBot("test-import-001", {
        "file_path": "C:\\Users\\Влад\\Documents\\Болбасовское.xls",
        "sheet_name": "Делянки"
    })
    
    task = bot.run()
    print("\n" + "="*60)
    print("TASK RESULT:")
    print("="*60)
    print(json.dumps(task.to_dict(), indent=2, ensure_ascii=False))
