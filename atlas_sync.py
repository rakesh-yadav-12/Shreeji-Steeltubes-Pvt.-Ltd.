"""One-time / any-time helper:  python atlas_sync.py

1. Connects to MongoDB Atlas using MONGO_URI / MONGO_DB from .env and checks that WRITING works
   (a read-only Atlas user is the #1 reason "data is not saving").
2. Creates all indexes (db.init) and shows how many records every collection holds.
3. Uploads every file that is still only on this computer / server disk
   (job_resumes/, vendor_docs/, uploads/) into Atlas (GridFS), so nothing is lost on redeploy.
   Files already in Atlas are skipped (use --force to overwrite them).
"""
import os, sys, re
from pathlib import Path
import db, filestore as FS

HERE = Path(__file__).resolve().parent
COLLECTIONS = [("enquiries", "Enquiry"), ("customers", "Customer (existing / new)"), ("users", "Website users (login)"),
               ("jobs", "Job applications"), ("vendors", "Vendor registrations"), ("contacts", "Contact details"),
               ("admins", "Admins"), ("documents", "Admin uploaded documents"), ("chat_state", "Chat state"),
               ("counters", "Counters"), ("hidden_files", "Hidden files"), ("gst_cache", "GST cache"), ("settings", "Settings")]
FOLDERS = [("job_resumes", HERE / "job_resumes"), ("vendor_docs", HERE / "vendor_docs"), ("uploads", HERE / "uploads")]


def main(force=False):
    uri = os.getenv("MONGO_URI", "")
    print("MONGO_URI :", re.sub(r"(://[^:/]+:)[^@]+@", r"\1****@", uri) or "(missing!)")
    d = db.database()
    print("Database  :", d.name, "   <- Atlas me isi naam ke database me data dikhega")

    # 1. write test
    try:
        hc = d["healthcheck_tmp"]
        r = hc.insert_one({"t": db.now_ist()}); hc.delete_one({"_id": r.inserted_id})
        print("Write test: OK (Atlas user can write)")
    except Exception as e:
        print("Write test: FAILED ->", e)
        print("   Agar error 'not authorized' jaisa ho: Atlas -> Database Access -> user ko 'Read and write to any database' role do.")
        return 1

    # 2. indexes + counts
    db.init(os.getenv("ADMIN_PHONE", "9930988307"), os.getenv("ADMIN_PASSWORD", "admin123"), os.getenv("ADMIN_NAME", "Admin"))
    print("\nCollection counts:")
    for name, label in COLLECTIONS:
        print(f"  {name:13s} {d[name].count_documents({}):6d}   {label}")

    # 3. files -> GridFS
    print("\nFiles -> Atlas (GridFS):")
    up = skip = 0
    for kind, root in FOLDERS:
        if not root.is_dir(): continue
        for p in sorted(root.rglob("*")):
            if not p.is_file() or "_tmp" in p.parts or p.name.startswith("."): continue
            key = f"{kind}/{p.relative_to(root).as_posix()}"
            if not force and FS.exists(key): skip += 1; continue
            if FS.put_path(key, str(p)): up += 1; print("  uploaded", key)
    print(f"  done: {up} uploaded, {skip} already in Atlas")
    return 0


if __name__ == "__main__":
    sys.exit(main("--force" in sys.argv))