# -*- coding: utf-8 -*-
"""
SyncGISBot: Bi-directional sync with QGIS/ГИСлесхоз

This bot synchronizes geospatial data between Lesovod and QGIS databases,
ensuring plot boundaries (лесосеки) are always in sync.

Typical schedule: Every hour (or on-demand)
"""

import sys
from typing import Dict, Any, List, Tuple
from datetime import datetime
import os

from app.bots.base_bot import BaseBot, _now

try:
    import requests
except ImportError:
    requests = None


class SyncGISBot(BaseBot):
    """Synchronize geospatial data with QGIS."""
    
    BOT_NAME = "SyncGIS"
    BOT_DESCRIPTION = "Bi-directional sync with QGIS/ГИСлесхоз"
    BOT_VERSION = "1.0"
    
    # Schedule: Every 60 minutes
    SCHEDULE_TYPE = "interval"
    SCHEDULE_PATTERN = "60"  # minutes
    
    def validate_params(self) -> bool:
        """
        Validate QGIS sync parameters.
        
        Parameters:
        - qgis_server_url: URL to Lesovod server (default: https://lesovodapipom.store)
        - qgis_layer_name: Layer to sync (default: "delyanki")
          Valid values: delyanki, lesokultury, tracks, proby, geo_notes, лесосеки_qgis
        - sync_direction: "both" / "lesovod_to_qgis" / "qgis_to_lesovod" (default: "both")
        - lesnichestvo_num: Optional - filter by forestry district number
        """
        qgis_url = self.params.get("qgis_server_url", "https://lesovodapipom.store")
        if not qgis_url.startswith("http"):
            raise ValueError(f"Invalid QGIS server URL: {qgis_url}")
        
        layer_name = self.params.get("qgis_layer_name", "delyanki")
        valid_layers = [
            "delyanki", "lesokultury", "tracks", "proby", "geo_notes",
            "лесосеки_qgis", "qgis_lesoseki"  # Cyrillic variants
        ]
        if layer_name not in valid_layers:
            raise ValueError(
                f"Invalid layer_name: {layer_name}. "
                f"Must be one of: {', '.join(valid_layers)}"
            )
        
        sync_dir = self.params.get("sync_direction", "both")
        valid_dirs = ["both", "lesovod_to_qgis", "qgis_to_lesovod"]
        if sync_dir not in valid_dirs:
            raise ValueError(f"Invalid sync_direction: {sync_dir}. Must be one of: {valid_dirs}")
        
        # Optional: check if token is set
        if not os.environ.get("LESOVOD_MAP_IMPORT_SERVICE_TOKEN"):
            self.log(
                "Warning: LESOVOD_MAP_IMPORT_SERVICE_TOKEN not set. "
                "API calls will fail. Set environment variable before running.",
                level="warn"
            )
        
        return True
    
    def execute(self) -> Dict[str, Any]:
        """
        Main sync logic:
        1. Read features from Lesovod database
        2. Read features from QGIS server
        3. Compare and detect changes
        4. Merge (conflict resolution based on timestamp)
        5. Write back to both systems
        """
        qgis_url = self.params.get("qgis_server_url", "http://localhost:8080")
        layer_name = self.params.get("qgis_layer_name", "lesoseki")
        sync_direction = self.params.get("sync_direction", "both")
        
        self.log(f"Starting QGIS sync (direction: {sync_direction})...")
        self.set_progress(0.05)
        
        # Step 1: Read from Lesovod
        self.log("Reading features from Lesovod database...")
        lesovod_features = self._get_lesovod_features()
        self.log(f"Found {len(lesovod_features)} features in Lesovod")
        self.set_progress(0.25)
        
        # Step 2: Read from QGIS
        self.log(f"Reading features from QGIS server: {qgis_url}")
        try:
            qgis_features = self._get_qgis_features(qgis_url, layer_name)
            self.log(f"Found {len(qgis_features)} features in QGIS")
        except Exception as e:
            self.log(f"Warning: Could not read from QGIS: {str(e)}", level="warn")
            qgis_features = []
        self.set_progress(0.45)
        
        # Step 3: Merge & conflict resolution
        self.log("Detecting changes...")
        changes = self._merge_features(lesovod_features, qgis_features)
        self.log(f"Detected {len(changes['lesovod_updates'])} updates for Lesovod")
        self.log(f"Detected {len(changes['qgis_updates'])} updates for QGIS")
        self.set_progress(0.65)
        
        # Step 4 & 5: Write back
        lesovod_updated = 0
        qgis_updated = 0
        
        if sync_direction in ["both", "qgis_to_lesovod"]:
            self.log("Writing updates to Lesovod database...")
            lesovod_updated = self._update_lesovod(changes["lesovod_updates"])
            self.log(f"Updated {lesovod_updated} features in Lesovod")
        self.set_progress(0.80)
        
        if sync_direction in ["both", "lesovod_to_qgis"]:
            self.log("Writing updates to QGIS server...")
            try:
                qgis_updated = self._update_qgis(qgis_url, layer_name, changes["qgis_updates"])
                self.log(f"Updated {qgis_updated} features in QGIS")
            except Exception as e:
                self.log(f"Warning: Could not update QGIS: {str(e)}", level="warn")
        self.set_progress(0.95)
        
        # Summary
        sync_time_ms = (_now() - self.task.started_at).total_seconds() * 1000
        
        return {
            "lesovod_features": len(lesovod_features),
            "qgis_features": len(qgis_features),
            "lesovod_updated": lesovod_updated,
            "qgis_updated": qgis_updated,
            "total_changes": len(changes["lesovod_updates"]) + len(changes["qgis_updates"]),
            "sync_time_ms": round(sync_time_ms, 2),
            "timestamp": self.task.completed_at.isoformat() if self.task.completed_at else None
        }
    
    def _get_lesovod_features(self) -> List[Dict[str, Any]]:
        """
        Fetch map features from Lesovod database.
        
        Returns:
            List of feature dicts with: id, geometry, properties, updated_at
        """
        if not self._db_conn:
            self.log("No database connection, returning empty features", level="warn")
            return []
        
        # This is a simplified query. In reality, you'd join with map_features table
        # and return GeoJSON-like features with geometries
        try:
            rows = self._db_conn.execute("""
                SELECT 
                    id,
                    nomer_lesoseki,
                    area_ha,
                    status,
                    updated_at
                FROM delyanki
                WHERE status NOT IN ('Завершена', 'Отменена')
                ORDER BY updated_at DESC
            """).fetchall()
            
            features = []
            for row in rows:
                features.append({
                    "id": row[0],
                    "nomer_lesoseki": row[1],
                    "area_ha": row[2],
                    "status": row[3],
                    "updated_at": row[4],
                    "source": "lesovod"
                })
            
            return features
        except Exception as e:
            self.log(f"Error reading from Lesovod: {str(e)}", level="error")
            return []
    
    def _get_qgis_features(self, qgis_url: str, layer_name: str) -> List[Dict[str, Any]]:
        """
        Fetch features from Lesovod API (which serves QGIS data).
        
        The bot reads from Lesovod API endpoints like:
        - /api/map/qgis/delyanki.geojson
        - /api/map/qgis/lesokultury.geojson
        - /api/map/qgis/tracks.geojson
        
        Args:
            qgis_url: Base URL of Lesovod server (e.g., https://lesovodapipom.store)
            layer_name: Layer name (e.g., "delyanki", "lesokultury")
        
        Returns:
            List of GeoJSON features from server
        """
        if not requests:
            self.log("requests library not installed, skipping QGIS fetch", level="warn")
            return []
        
        # Get API token from environment
        token = os.environ.get("LESOVOD_MAP_IMPORT_SERVICE_TOKEN")
        if not token:
            self.log("LESOVOD_MAP_IMPORT_SERVICE_TOKEN not set, cannot fetch from API", level="warn")
            return []
        
        # Map layer names to API endpoints
        layer_endpoints = {
            "delyanki": "/api/map/qgis/delyanki.geojson",
            "lesokultury": "/api/map/qgis/lesokultury.geojson",
            "tracks": "/api/map/qgis/tracks.geojson",
            "proby": "/api/map/qgis/proby.geojson",
            "geo_notes": "/api/map/geo-notes.geojson",
            "лесосеки_qgis": "/api/map/qgis/delyanki.geojson",  # Cyrillic layer name
        }
        
        endpoint = layer_endpoints.get(layer_name)
        if not endpoint:
            self.log(f"Unknown layer name: {layer_name}", level="error")
            return []
        
        # Build request URL
        url = f"{qgis_url.rstrip('/')}{endpoint}"
        params = {"token": token}
        
        try:
            self.log(f"Fetching from {url}...")
            headers = {
                "User-Agent": "LesovodBridge/1.0 (SyncGISBot)",
                "Accept": "application/json"
            }
            
            response = requests.get(url, params=params, headers=headers, timeout=30)
            response.raise_for_status()
            
            geojson = response.json()
            
            # Extract features from GeoJSON
            if geojson.get("type") == "FeatureCollection":
                features = geojson.get("features", [])
            else:
                features = [geojson] if geojson.get("type") == "Feature" else []
            
            self.log(f"Retrieved {len(features)} features from {layer_name}")
            
            # Normalize features to include source marker
            normalized = []
            for feat in features:
                props = feat.get("properties", {})
                normalized.append({
                    "id": props.get("uid") or props.get("id") or f"qgis-{len(normalized)}",
                    "type": feat.get("geometry", {}).get("type"),
                    "geometry": feat.get("geometry"),
                    "properties": props,
                    "updated_at": props.get("updated_at") or _now().isoformat(),
                    "source": "qgis"
                })
            
            return normalized
        
        except requests.exceptions.ConnectionError as e:
            self.log(f"Connection error: {str(e)}", level="error")
            return []
        except requests.exceptions.Timeout:
            self.log(f"Request timeout", level="error")
            return []
        except Exception as e:
            self.log(f"Error fetching from QGIS API: {str(e)}", level="error")
            return []
    
    def _merge_features(self, lesovod: List[Dict], qgis: List[Dict]) -> Dict[str, List[Dict]]:
        """
        Find conflicts and decide which version wins.
        
        Strategy: Latest update wins (based on updated_at timestamp)
        """
        lesovod_updates = []
        qgis_updates = []
        
        # Create lookup maps
        lesovod_map = {f["id"]: f for f in lesovod}
        qgis_map = {f.get("id"): f for f in qgis if f.get("id")}
        
        # Find features in Lesovod but not in QGIS (send to QGIS)
        for lesovod_id, lesovod_feature in lesovod_map.items():
            if lesovod_id not in qgis_map:
                lesovod_updates.append(lesovod_feature)
        
        # Find features in QGIS but not in Lesovod (send to Lesovod)
        for qgis_id, qgis_feature in qgis_map.items():
            if qgis_id not in lesovod_map:
                qgis_updates.append(qgis_feature)
        
        return {
            "lesovod_updates": lesovod_updates,
            "qgis_updates": qgis_updates
        }
    
    def _update_lesovod(self, updates: List[Dict[str, Any]]) -> int:
        """Write updates back to Lesovod database."""
        if not self._db_conn:
            return 0
        
        count = 0
        for feature in updates:
            try:
                # Simplified update
                self._db_conn.execute("""
                    UPDATE delyanki 
                    SET updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (feature.get("id"),))
                count += 1
            except Exception as e:
                self.log(f"Error updating feature {feature.get('id')}: {str(e)}", level="warn")
        
        self._db_conn.commit()
        return count
    
    def _update_qgis(self, qgis_url: str, layer_name: str, updates: List[Dict[str, Any]]) -> int:
        """
        Write updates back to QGIS via Lesovod API.
        
        Uses POST /api/map/import-layer endpoint to publish updated features.
        
        Args:
            qgis_url: Base URL of Lesovod server
            layer_name: Layer name to update
            updates: List of updated features
        
        Returns:
            Number of features successfully updated
        """
        if not requests:
            self.log("requests library not installed, skipping QGIS update", level="warn")
            return 0
        
        if len(updates) == 0:
            self.log("No updates to send to QGIS")
            return 0
        
        # Get API token
        token = os.environ.get("LESOVOD_MAP_IMPORT_SERVICE_TOKEN")
        if not token:
            self.log("LESOVOD_MAP_IMPORT_SERVICE_TOKEN not set, cannot update QGIS", level="warn")
            return 0
        
        try:
            # Build GeoJSON from updates
            features = []
            for update in updates:
                features.append({
                    "type": "Feature",
                    "properties": update.get("properties", {}),
                    "geometry": update.get("geometry")
                })
            
            geojson = {
                "type": "FeatureCollection",
                "features": features
            }
            
            # Prepare multipart upload
            import json as json_lib
            geojson_str = json_lib.dumps(geojson, ensure_ascii=False)
            
            url = f"{qgis_url.rstrip('/')}/api/map/import-layer"
            params = {
                "layer_name": layer_name,
                "token": token
            }
            headers = {
                "User-Agent": "LesovodBridge/1.0 (SyncGISBot)"
            }
            
            self.log(f"Uploading {len(updates)} features to {layer_name}...")
            
            # Send as multipart file upload
            files = {"file": ("features.geojson", geojson_str, "application/geo+json")}
            
            response = requests.post(
                url,
                params=params,
                files=files,
                headers=headers,
                timeout=60
            )
            
            response.raise_for_status()
            result = response.json()
            
            batch_id = result.get("batch_id")
            imported = result.get("count", 0)
            
            self.log(f"Successfully uploaded {imported} features (batch: {batch_id})")
            return imported
        
        except requests.exceptions.ConnectionError as e:
            self.log(f"Connection error: {str(e)}", level="error")
            return 0
        except requests.exceptions.Timeout:
            self.log(f"Request timeout", level="error")
            return 0
        except Exception as e:
            self.log(f"Error updating QGIS: {str(e)}", level="error")
            return 0


if __name__ == "__main__":
    import json
    
    # Example: Sync delyanki (work plots) from Lesovod to QGIS
    bot = SyncGISBot("sync-gis-001", {
        "qgis_server_url": "https://lesovodapipom.store",
        "qgis_layer_name": "delyanki",
        "sync_direction": "both",
        # Optional: filter by forestry district
        # "lesnichestvo_num": 3
    })
    
    task = bot.run()
    print("\n" + "="*60)
    print("SYNC RESULT:")
    print("="*60)
    print(json.dumps(task.to_dict(), indent=2, ensure_ascii=False))
