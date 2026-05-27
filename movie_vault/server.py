"""FastAPI backend server wrapper for Movie Vault Manager."""

from __future__ import annotations

import os
import sys
import threading
from typing import Any, Optional, List
from pathlib import Path
from fastapi import FastAPI, HTTPException, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Import existing core modules
from movie_vault.core.db import (
    init_db,
    list_hdds,
    remove_hdd,
    upsert_hdd,
    get_hdd_by_uuid,
    count_library_items_for_hdd,
    count_scan_history_for_hdd,
    count_library_items_filtered,
    list_library_items_paged,
    get_library_item_by_id,
    update_library_item_watch_status,
    update_library_item_rating,
    list_all_tags_as_dicts,
    list_random_history,
    insert_random_history,
    get_active_hdds,
)
from movie_vault.core.hdd_identifier import refresh_active_hdds_in_db, register_hdd_root, IDENTITY_FILENAME
from movie_vault.core.scanner import scan_direct_child_folders, build_item_path
from movie_vault.core.randomizer import pick_random_item
from movie_vault.core.backup import backup_database, export_library_to_json, import_library_from_json
from movie_vault.core.paths import get_data_dir, get_backups_dir, get_database_path

# Initialize DB schema
init_db()

app = FastAPI(title="Movie Vault Manager API")

# Enable CORS for frontend development server (Vite uses 5173 by default)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global background scanning status tracking
scan_status = {
    "is_scanning": False,
    "current_hdd_uuid": None,
    "error": None,
    "summary": None
}

# --- Pydantic Request Models ---

class RegisterHDDRequest(BaseModel):
    mount_path: str
    display_name: Optional[str] = None
    create_if_missing: bool = True

class ImportHDDRequest(BaseModel):
    mount_path: str

class RenameHDDRequest(BaseModel):
    hdd_uuid: str
    display_name: str
    mount_path: Optional[str] = None
    is_active: int = 0

class ScanFolderRequest(BaseModel):
    hdd_uuid: str
    mount_path: str
    scan_root: str

class UpdateWatchStatusRequest(BaseModel):
    watch_status: str

class UpdateRatingRequest(BaseModel):
    rating: Optional[int] = None

class LibraryFilterRequest(BaseModel):
    search_text: Optional[str] = None
    hdd_uuid: Optional[str] = None
    active_only: bool = False
    include_missing: bool = True
    page_size: int = 250
    page: int = 1

class RandomPickRequest(BaseModel):
    hdd_uuids: Optional[List[str]] = None
    include_missing: bool = False
    min_rating: Optional[int] = None
    max_rating: Optional[int] = None
    watch_statuses: Optional[List[str]] = None
    tag_names: Optional[List[str]] = None
    exclude_recently_picked_count: int = 20

class BackupRequest(BaseModel):
    destination_path: str

class JSONImportRequest(BaseModel):
    source_path: str


class UpdateHDDStyleRequest(BaseModel):
    visual_style: str


class UpdateItemCoverRequest(BaseModel):
    image_base64: str

# --- Endpoints: System Info & Paths ---

@app.get("/api/system/info")
def get_system_info():
    """Return app data directories and database files info."""
    db_path = get_database_path()
    db_size = db_path.stat().st_size if db_path.exists() else 0
    return {
        "database_path": str(db_path),
        "database_size_bytes": db_size,
        "backups_dir": str(get_backups_dir()),
        "data_dir": str(get_data_dir()),
        "identity_filename": IDENTITY_FILENAME
    }

@app.post("/api/system/open-data-folder")
def open_data_folder():
    """Open app data directory in system explorer."""
    try:
        data_dir = get_data_dir()
        if sys.platform.startswith("win"):
            os.startfile(str(data_dir))
        elif sys.platform == "darwin":
            import subprocess
            subprocess.run(["open", str(data_dir)], check=False)
        else:
            import subprocess
            subprocess.run(["xdg-open", str(data_dir)], check=False)
        return {"status": "success", "message": "Opened data folder"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

# --- Endpoints: HDD Management ---

@app.get("/api/hdds")
def get_hdds():
    """Retrieve all registered HDDs and currently active mounted HDDs."""
    try:
        all_hdds = list_hdds()
        active_hdds = get_active_hdds()
        active_uuids = {h["hdd_uuid"] for h in active_hdds}
        
        # Merge active metadata status
        hdds_list = []
        for hdd in all_hdds:
            is_active = hdd["hdd_uuid"] in active_uuids
            # Retrieve last active mount path if active
            mount_path = next((h["mount_path"] for h in active_hdds if h["hdd_uuid"] == hdd["hdd_uuid"]), hdd.get("last_mount_path"))
            
            hdds_list.append({
                "hdd_uuid": hdd["hdd_uuid"],
                "display_name": hdd["display_name"],
                "last_mount_path": mount_path,
                "is_active": is_active,
                "created_at": hdd.get("created_at"),
                "last_seen_at": hdd.get("last_seen_at"),
                "movie_count": count_library_items_for_hdd(hdd["hdd_uuid"]),
                "scan_count": count_scan_history_for_hdd(hdd["hdd_uuid"]),
                "visual_style": hdd.get("visual_style") or "cyberpunk",
            })
        return hdds_list
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/api/hdds/register")
def register_hdd(payload: RegisterHDDRequest):
    """Register a new HDD root mount and create identity file."""
    try:
        result = register_hdd_root(
            root_path=Path(payload.mount_path),
            display_name=payload.display_name,
            create_if_missing=payload.create_if_missing
        )
        return {
            "status": "success",
            "hdd_uuid": result["identity"]["hdd_id"],
            "display_name": result["identity"]["name"],
            "identity_path": str(result["identity_path"])
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/hdds/import")
def import_hdd(payload: ImportHDDRequest):
    """Import an existing HDD root mount containing an identity file."""
    try:
        result = register_hdd_root(
            root_path=Path(payload.mount_path),
            create_if_missing=False
        )
        return {
            "status": "success",
            "hdd_uuid": result["identity"]["hdd_id"],
            "display_name": result["identity"]["name"],
            "identity_path": str(result["identity_path"])
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/hdds/refresh")
def refresh_hdds():
    """Discover actively mounted drives and update active/inactive flags."""
    try:
        active_hdds = refresh_active_hdds_in_db()
        return {
            "status": "success",
            "active_count": len(active_hdds),
            "active_hdds": active_hdds
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/api/hdds/rename")
def rename_hdd(payload: RenameHDDRequest):
    """Rename an HDD display name in the SQLite database."""
    try:
        upsert_hdd(
            hdd_uuid=payload.hdd_uuid,
            display_name=payload.display_name,
            mount_path=payload.mount_path,
            is_active=payload.is_active
        )
        return {"status": "success", "message": "HDD display name updated"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/hdds/{hdd_uuid}/style")
def update_hdd_style(hdd_uuid: str, payload: UpdateHDDStyleRequest):
    """Update the visual style of a registered HDD."""
    try:
        from movie_vault.core.db import update_hdd_visual_style
        update_hdd_visual_style(hdd_uuid, payload.visual_style)
        return {"status": "success", "message": "HDD style updated"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.delete("/api/hdds/{hdd_uuid}")
def delete_hdd(hdd_uuid: str):
    """Remove HDD record, dependent scan entries and items from SQLite."""
    try:
        hdd = get_hdd_by_uuid(hdd_uuid)
        if not hdd:
            raise HTTPException(status_code=444, detail="HDD record not found")
        
        # 1. Physical delete of identity file from disk if accessible
        mount_path_str = hdd.get("last_mount_path")
        if mount_path_str:
            try:
                identity_path = Path(mount_path_str) / IDENTITY_FILENAME
                if identity_path.exists() and identity_path.is_file():
                    os.remove(identity_path)
            except Exception as exc:
                print(f"Non-fatal error removing identity file {IDENTITY_FILENAME}: {exc}")

        # 2. Delete database records
        summary = remove_hdd(hdd_uuid)
        return {
            "status": "success",
            "hdd_name": hdd["display_name"],
            "removed_library_items": summary["removed_library_items_count"],
            "removed_item_tag_links": summary["removed_item_tag_links_count"],
            "removed_scan_history": summary["removed_scan_history_count"],
            "removed_random_history": summary["removed_random_history_count"]
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

# --- Endpoints: Scanning ---

def _run_scan_thread(hdd_uuid: str, mount_path: str, scan_root: str):
    """Internal helper running folder scanning in a locked thread."""
    global scan_status
    try:
        summary = scan_direct_child_folders(
            hdd_uuid=hdd_uuid,
            mount_path=mount_path,
            scan_root=scan_root
        )
        scan_status["summary"] = summary
        scan_status["error"] = None
    except Exception as exc:
        scan_status["error"] = str(exc)
        scan_status["summary"] = None
    finally:
        scan_status["is_scanning"] = False

@app.post("/api/scan")
def trigger_scan(payload: ScanFolderRequest, background_tasks: BackgroundTasks):
    """Start scanning a folder in the background."""
    global scan_status
    if scan_status["is_scanning"]:
        raise HTTPException(status_code=400, detail="A folder scan is already in progress.")
    
    scan_status["is_scanning"] = True
    scan_status["current_hdd_uuid"] = payload.hdd_uuid
    scan_status["error"] = None
    scan_status["summary"] = None
    
    background_tasks.add_task(
        _run_scan_thread,
        hdd_uuid=payload.hdd_uuid,
        mount_path=payload.mount_path,
        scan_root=payload.scan_root
    )
    return {"status": "started", "message": "Scan started in background"}

@app.get("/api/scan/status")
def get_scan_status():
    """Retrieve scanning status and result summary."""
    return scan_status

# --- Endpoints: Catalog Browsing ---

def _map_db_item_to_frontend(item: dict) -> dict:
    """Map database schema fields to be 100% compatible with frontend React expectations."""
    if not item:
        return item
    mapped = dict(item)
    mapped["name"] = item.get("title", "")
    mapped["created_at"] = item.get("last_scanned_at", "")
    mapped["is_active"] = bool(item.get("hdd_is_active", False))
    
    # Add high-speed HTTP streaming URL for the cover if cover_image_path is present
    if item.get("cover_image_path"):
        mapped["cover_url"] = f"http://127.0.0.1:5000/api/items/{item['id']}/cover-image"
    else:
        mapped["cover_url"] = None

    tags_text = item.get("tags_text")
    if tags_text:
        mapped["tags"] = [t.strip() for t in tags_text.split(",") if t.strip()]
    else:
        mapped["tags"] = []
    return mapped

@app.post("/api/items")
def get_items(payload: LibraryFilterRequest):
    """Browse library items using filters and pagination."""
    try:
        filters = {
            "search_text": payload.search_text.strip() if payload.search_text else None,
            "hdd_uuid": payload.hdd_uuid,
            "active_only": payload.active_only,
            "include_missing": payload.include_missing
        }
        
        total_count = count_library_items_filtered(**filters)
        
        page_size = payload.page_size
        offset = (payload.page - 1) * page_size
        
        items = list_library_items_paged(
            **filters,
            limit=page_size,
            offset=offset,
            include_tags=True
        )
        
        mapped_items = [_map_db_item_to_frontend(item) for item in items]
        
        return {
            "total_items": total_count,
            "page": payload.page,
            "page_size": page_size,
            "total_pages": max((total_count + page_size - 1) // page_size, 1),
            "items": mapped_items
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@app.get("/api/items/{item_id}")
def get_item(item_id: int):
    """Get single library item details."""
    try:
        item = get_library_item_by_id(item_id)
        if not item:
            raise HTTPException(status_code=404, detail="Library item not found")
        return _map_db_item_to_frontend(item)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/api/items/{item_id}/watch")
def update_watch(item_id: int, payload: UpdateWatchStatusRequest):
    """Update watch status badge of an item."""
    try:
        update_library_item_watch_status(item_id, payload.watch_status)
        return {"status": "success", "message": "Watch status updated"}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/items/{item_id}/rating")
def update_rating(item_id: int, payload: UpdateRatingRequest):
    """Update user star rating of an item."""
    try:
        update_library_item_rating(item_id, payload.rating)
        return {"status": "success", "message": "Rating updated"}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/items/{item_id}/cover")
def update_item_cover(item_id: int, payload: UpdateItemCoverRequest):
    """Save an uploaded cover image directly inside the movie folder on HDD, and update the database."""
    try:
        import base64
        from movie_vault.core.db import get_library_item_by_id, update_library_item_cover
        
        # 1. Fetch item
        item = get_library_item_by_id(item_id)
        if not item:
            raise HTTPException(status_code=404, detail="Library item not found")
            
        # 2. Verify HDD is active and mounted
        mount_path = item.get("last_mount_path")
        if not mount_path or not item.get("hdd_is_active"):
            raise HTTPException(status_code=400, detail="The HDD containing this item is not active or mounted.")
            
        # 3. Formulate absolute path
        from pathlib import Path
        from movie_vault.core.scanner import build_item_path
        
        item_dir = build_item_path(mount_path, item["relative_path"])
        if not item_dir.exists() or not item_dir.is_dir():
            raise HTTPException(status_code=400, detail=f"Item directory does not exist or is not a directory: {item_dir}")
            
        # 4. Decode base64
        try:
            # Handle possible data URL prefix like "data:image/jpeg;base64,"
            header = "base64,"
            data_str = payload.image_base64
            if header in data_str:
                data_str = data_str.split(header)[1]
            img_data = base64.b64decode(data_str)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid base64 image data.")
            
        # 5. Save file as cover.jpg inside the folder
        cover_file_path = item_dir / "cover.jpg"
        with open(cover_file_path, "wb") as f:
            f.write(img_data)
            
        # 6. Update database cover path
        relative_cover_path = f"{item['relative_path']}/cover.jpg"
        update_library_item_cover(item_id, relative_cover_path)
        
        return {
            "status": "success",
            "message": f"Cover image saved successfully inside item folder: {cover_file_path}",
            "cover_image_path": relative_cover_path
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/items/{item_id}/cover-image")
def get_item_cover_image(item_id: int):
    """Serve the cover image file directly from the active HDD mount path."""
    try:
        from fastapi.responses import FileResponse
        from movie_vault.core.db import get_library_item_by_id
        item = get_library_item_by_id(item_id)
        if not item or not item.get("cover_image_path"):
            raise HTTPException(status_code=404, detail="Cover image not set")
            
        mount_path = item.get("last_mount_path")
        if not mount_path:
            raise HTTPException(status_code=400, detail="HDD containing this item is not active or mounted.")
            
        from movie_vault.core.scanner import build_item_path
        cover_path = build_item_path(mount_path, item["cover_image_path"])
        if not cover_path.exists() or not cover_path.is_file():
            raise HTTPException(status_code=404, detail=f"Cover file not found at: {cover_path}")
            
        suffix = cover_path.suffix.lower()
        media_type = "image/jpeg"
        if suffix == ".png":
            media_type = "image/png"
        elif suffix == ".webp":
            media_type = "image/webp"
            
        return FileResponse(str(cover_path), media_type=media_type)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/items/{item_id}/open")
def open_item_folder(item_id: int):
    """Trigger opening folder path in native explorer."""
    try:
        item = get_library_item_by_id(item_id)
        if not item:
            raise HTTPException(status_code=404, detail="Library item not found")
        
        mount_path = item.get("last_mount_path")
        if not mount_path:
            raise HTTPException(status_code=400, detail="This item does not have a current mount path.")
            
        folder_path = build_item_path(str(mount_path), str(item.get("relative_path") or ""))
        if not folder_path.exists():
            raise HTTPException(status_code=400, detail=f"The folder does not exist at the current mount path: {folder_path}")
            
        # Open in system file explorer
        if sys.platform.startswith("win"):
            os.startfile(str(folder_path))
        elif sys.platform == "darwin":
            import subprocess
            subprocess.run(["open", str(folder_path)], check=False)
        else:
            import subprocess
            subprocess.run(["xdg-open", str(folder_path)], check=False)
            
        return {"status": "success", "message": "Opened path in explorer"}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@app.get("/api/tags")
def get_tags():
    """List all unique tags."""
    try:
        return list_all_tags_as_dicts()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

# --- Endpoints: Random Picker ---

@app.post("/api/random/pick")
def pick_random(payload: RandomPickRequest):
    """Pick a random item matching selected filter options."""
    try:
        picked = pick_random_item(
            hdd_uuid=payload.hdd_uuids,
            active_only=False,  # Match Library defaults so items are pickable even if drive active flag isn't refreshed
            include_missing=payload.include_missing,
            min_rating=payload.min_rating,
            watch_statuses=payload.watch_statuses,
            tag_names=payload.tag_names,
            avoid_recent_limit=payload.exclude_recently_picked_count
        )
        
        if not picked or picked.get("item") is None:
            return {"status": "no_match", "message": "No movies matched the random filters"}
        
        # Save to selection history
        import json
        filters_json = json.dumps({
            "hdd_uuids": payload.hdd_uuids,
            "min_rating": payload.min_rating,
            "max_rating": payload.max_rating,
            "watch_statuses": payload.watch_statuses,
            "tag_names": payload.tag_names
        })
        
        from datetime import datetime, timezone
        picked_at = datetime.now(timezone.utc).isoformat()
        insert_random_history(picked["item"]["id"], picked_at, filters_json)
        
        return {
            "status": "success",
            "item": _map_db_item_to_frontend(picked["item"])
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@app.get("/api/random/history")
def get_random_history_list(limit: int = 20):
    """List recent picks from randomizer history."""
    try:
        history = list_random_history(limit=limit)
        mapped_history = []
        for entry in history:
            mapped_entry = dict(entry)
            mapped_entry["item_name"] = entry.get("title", "")
            mapped_history.append(mapped_entry)
        return mapped_history
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

# --- Endpoints: Maintenance & Backups ---

@app.post("/api/maintenance/backup")
def create_backup(payload: BackupRequest):
    """Create full copy SQLite DB backup at target path."""
    try:
        summary = backup_database(payload.destination_path)
        return {
            "status": "success",
            "destination_path": summary["destination_path"],
            "size_bytes": summary["size_bytes"]
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/api/maintenance/export")
def export_json(payload: BackupRequest):
    """Export database items to UTF-8 JSON file."""
    try:
        summary = export_library_to_json(payload.destination_path)
        return {
            "status": "success",
            "destination_path": summary["destination_path"],
            "size_bytes": summary["size_bytes"],
            "stats": summary
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/api/maintenance/import")
def import_json(payload: JSONImportRequest):
    """Merge JSON export into active SQLite database."""
    try:
        summary = import_library_from_json(payload.source_path)
        return {
            "status": "success",
            "backup_created": summary["backup_created"]["destination_path"],
            "stats": summary
        }
    except Exception as exc:
        raise HTTPException(status_code=550, detail=str(exc))

# --- Launcher main wrapper ---
if __name__ == "__main__":
    import uvicorn
    import argparse
    
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    
    print(f"Starting Movie Vault Backend on {args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
