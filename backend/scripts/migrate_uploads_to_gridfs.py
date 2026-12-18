"""Migrate any existing local submission photos into MongoDB Atlas GridFS."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gridfs import GridFS  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.database.mongodb import mongo_manager  # noqa: E402
from app.database.seed import seed_reference_data  # noqa: E402


def main() -> None:
    if not mongo_manager.connect() or mongo_manager.db is None:
        print(f"ERROR: {mongo_manager.connection_error}")
        sys.exit(1)

    db = mongo_manager.db
    seed_reference_data(db)
    fs = GridFS(db, collection="media_files")
    upload_dir = get_settings().UPLOAD_DIR

    migrated = 0
    for doc in db.submissions.find():
        updates = {}
        for slot_key, fid_key in [
            ("before_image_url", "before_file_id"),
            ("after_image_url", "after_file_id"),
        ]:
            url = doc.get(slot_key, "")
            if url.startswith("/uploads/") and not doc.get(fid_key):
                disk_path = upload_dir / Path(url).name
                if disk_path.exists():
                    fid = str(
                        fs.put(
                            disk_path.read_bytes(),
                            filename=disk_path.name,
                            content_type="image/jpeg",
                        )
                    )
                    updates[fid_key] = fid
                    updates[slot_key] = f"/api/media/{fid}"
                    migrated += 1
        if updates:
            db.submissions.update_one({"_id": doc["_id"]}, {"$set": updates})

    total_files = db["media_files.files"].count_documents({})
    print(f"Migrated {migrated} submission images into MongoDB GridFS (total stored files: {total_files}).")
    mongo_manager.close()


if __name__ == "__main__":
    main()
