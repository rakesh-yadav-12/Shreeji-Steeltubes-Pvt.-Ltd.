"""Purane Atlas cluster se naye Atlas cluster me poora data copy karta hai (enquiries, customers, users, jobs,
vendors, admins, counters, settings ... + GridFS files).

Chalane se pehle .env me ye dono hone chahiye:
    OLD_MONGO_URI = purane cluster ka URI (pcou4xf wala)      OLD_MONGO_DB = srj_bot  (ya jo pehle MONGO_DB tha)
    MONGO_URI     = naye cluster ka URI (yeuljel wala)         MONGO_DB     = srj_bot

Run:   python migrate_atlas.py            -> copy karta hai (jo already naye me hai use overwrite nahi karta ... same _id skip)
       python migrate_atlas.py --overwrite -> same _id ho to purane wale se replace kar deta hai
Purane cluster ko sirf PADHA jaata hai, usme kuch change/delete nahi hota.
"""
import os, sys
from pathlib import Path
from dotenv import load_dotenv
from pymongo import MongoClient, ReplaceOne
from pymongo.errors import BulkWriteError

load_dotenv(Path(__file__).resolve().parent / ".env", override=True)
OLD_URI, NEW_URI = os.getenv("OLD_MONGO_URI", "").strip(), os.getenv("MONGO_URI", "").strip()
OLD_DB, NEW_DB = os.getenv("OLD_MONGO_DB", "srj_bot"), os.getenv("MONGO_DB", "srj_bot")
OVERWRITE = "--overwrite" in sys.argv


def connect(uri, label):
    c = MongoClient(uri, serverSelectionTimeoutMS=20000, connectTimeoutMS=20000, socketTimeoutMS=60000)
    c.admin.command("ping")
    print(f"{label}: connected")
    return c


def main():
    if not OLD_URI or not NEW_URI:
        print("OLD_MONGO_URI aur MONGO_URI dono .env me chahiye."); return 1
    if OLD_URI.split("@")[-1].split("/")[0] == NEW_URI.split("@")[-1].split("/")[0] and OLD_DB == NEW_DB:
        print("Old aur new cluster/database same hain - kuch copy karne ki zaroorat nahi."); return 1
    try:
        old, new = connect(OLD_URI, "OLD"), connect(NEW_URI, "NEW")
    except Exception as e:
        print("Connect failed:", e.__class__.__name__, str(e)[:300]); return 1

    print("\nOLD cluster me ye databases hain:", [n for n in old.list_database_names() if n not in ("admin", "local", "config")])
    src, dst = old[OLD_DB], new[NEW_DB]
    names = [n for n in src.list_collection_names() if not n.startswith("system.") and n != "healthcheck_tmp"]
    if not names:
        print(f"\nOLD database '{OLD_DB}' khali hai. Upar ki list me se sahi naam chuno aur .env me OLD_MONGO_DB likho "
              f"(shayad srj_whatsapp_bot).")
        return 1

    print(f"\nCopy: OLD '{OLD_DB}'  ->  NEW '{NEW_DB}'   ({'overwrite' if OVERWRITE else 'skip existing'})\n")
    total = 0
    for n in sorted(names):
        docs, copied, batch = src[n].count_documents({}), 0, []
        def flush():
            nonlocal copied, batch
            if not batch: return
            try:
                if OVERWRITE:
                    r = dst[n].bulk_write([ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in batch], ordered=False)
                    copied += r.upserted_count + r.modified_count + r.matched_count
                else:
                    r = dst[n].insert_many(batch, ordered=False); copied += len(r.inserted_ids)
            except BulkWriteError as e:                 # duplicates (already copied) are skipped
                copied += e.details.get("nInserted", 0)
            batch = []
        for d in src[n].find():
            batch.append(d)
            if len(batch) >= 200: flush()
        flush()
        total += copied
        print(f"  {n:16s} old={docs:6d}   naye me copy hue={copied:6d}   ab naye me total={dst[n].count_documents({}):6d}")

    # indexes + first admin (db.init) naye cluster par
    import db
    db._db = None
    db.init(os.getenv("ADMIN_PHONE", "9930988307"), os.getenv("ADMIN_PASSWORD", "admin123"), os.getenv("ADMIN_NAME", "Admin"))
    print(f"\nDone. {total} records copy hue. Ab `python atlas_sync.py` chala ke counts check karo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
