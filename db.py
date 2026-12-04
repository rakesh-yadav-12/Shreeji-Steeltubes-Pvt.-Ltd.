"""MongoDB layer. Collections: admins, enquiries, customers, contacts, documents, chat_state, counters, jobs, vendors, users, hidden_files, gst_cache, settings (+ GridFS 'files' for uploaded files)."""
import os
from datetime import datetime, timedelta
from pathlib import Path
from werkzeug.security import generate_password_hash
from pymongo import ReturnDocument

# --- Load .env from this file's directory (robust to CWD) ---
from dotenv import load_dotenv
_ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=_ENV_PATH, override=True)

_db = None

def now_ist():
    return datetime.utcnow() + timedelta(hours=5, minutes=30)

def norm(phone):
    d = "".join(ch for ch in str(phone) if ch.isdigit())
    return "91" + d if len(d) == 10 else d

def fmt_phone(phone):
    """Display a stored (digits-only) phone as '+91 9930988307'."""
    d = "".join(ch for ch in str(phone or "") if ch.isdigit())
    if len(d) == 12 and d.startswith("91"):
        return "+91 " + d[2:]
    if len(d) == 10:
        return "+91 " + d
    return ("+" + d) if d else ""

def database():
    """Return the shared PyMongo database handle, creating it on first use.

    IMPORTANT: this used to raise SystemExit when MONGO_URI was missing or the
    first ping failed. SystemExit is not a normal Exception, so Flask/Gunicorn
    do NOT turn it into a clean 500 response - it can crash the worker thread
    outright, which is exactly what produced the unexplained "Server error"
    visitors saw on the /auth "enter your details" page (that POST is almost
    always the very first database call a freshly-started/forked worker makes,
    e.g. right after the Render free-plan instance wakes up from sleep, when a
    slow DNS/connect can make the very first ping time out even though Mongo
    itself is fine a second later). We now raise a normal RuntimeError instead
    (so it is caught like any other error and reported as a clean JSON/HTML
    error instead of crashing the worker), and a failed attempt is never
    cached, so the very next request simply tries to connect again instead of
    staying broken until the process restarts.
    """
    global _db
    if _db is None:
        uri = os.getenv("MONGO_URI")
        name = os.getenv("MONGO_DB", "srj_bot")

        if not uri:
            raise RuntimeError(
                f"MONGO_URI is not set. Expected a .env file at: {_ENV_PATH} "
                "with a line like MONGO_URI=mongodb+srv://user:pass@cluster0.xxxxx.mongodb.net/srj_whatsapp_bot"
            )

        if uri.startswith("mongomock"):            # only used for automated tests
            import mongomock
            client = mongomock.MongoClient()
        else:
            from pymongo import MongoClient
            # Slightly longer timeouts than before + retryWrites/retryReads so a brief
            # cold-start network blip (common right after a free-plan instance wakes up)
            # gets retried by the driver instead of failing the very first request.
            client = MongoClient(uri, serverSelectionTimeoutMS=20000, connectTimeoutMS=20000,
                                 socketTimeoutMS=20000, retryWrites=True, retryReads=True)
            try:
                client.admin.command("ping")
            except Exception as e:
                # Do NOT cache this client / do NOT crash the process - just fail this one
                # request cleanly; the next request (or the next retry below) gets a fresh attempt.
                raise RuntimeError(
                    f"Cannot connect to MongoDB at the moment ({e.__class__.__name__}: {e}). "
                    "Check Atlas Network Access (add 0.0.0.0/0), DB user credentials, "
                    "and that the cluster is running."
                )
        _db = client[name]
    return _db

def init(admin_phone, admin_pass, admin_name):
    d = database()
    d.admins.create_index("phone", unique=True)
    # existing admins get a username (= their mobile number) so everybody can log in with a username too
    for a in d.admins.find({"$or": [{"username": {"$exists": False}}, {"username": None}, {"username": ""}]}):
        d.admins.update_one({"_id": a["_id"]}, {"$set": {"username": a["phone"]}})
    try: d.admins.create_index("username", unique=True, partialFilterExpression={"username": {"$type": "string"}})
    except Exception as e: print("username index:", e)
    d.enquiries.create_index("no", unique=True)
    d.customers.create_index("phone")
    for col, key, uniq in (("jobs", "no", True), ("vendors", "no", True), ("documents", "category", False)):
        try: d[col].create_index(key, unique=uniq)
        except Exception as e: print(f"{col}.{key} index:", e)
    if not d.admins.find_one({"phone": norm(admin_phone)}):
        d.admins.insert_one({"name": admin_name, "phone": norm(admin_phone),
                             "password_hash": generate_password_hash(admin_pass),
                             "username": norm(admin_phone), "active": True, "job_notify": False, "created": now_ist()})
    if d.contacts.count_documents({}) == 0:
        d.contacts.insert_many([{"department": x, "name": "Update in admin panel", "designation": "-",
                                 "phone": "-", "email": "-"} for x in
                                ["Sales", "Account", "Payment", "Godown", "Operation", "Admin"]])

def next_no(name="enquiry"):
    r = database().counters.find_one_and_update({"_id": name}, {"$inc": {"seq": 1}},
                                                upsert=True, return_document=ReturnDocument.AFTER)
    return r["seq"]

def sync_enquiry_counter():
    """After enquiries are deleted: move the 'enquiry' counter back to the highest remaining enquiry no
    (0 when none are left), so the next enquiry continues from there (all deleted -> next is #1)."""
    d = database()
    top = d.enquiries.find_one({}, {"no": 1}, sort=[("no", -1)])
    d.counters.update_one({"_id": "enquiry"}, {"$set": {"seq": int((top or {}).get("no") or 0)}}, upsert=True)

def get_state(key):
    r = database().chat_state.find_one({"_id": key})
    return (r.get("state", "MENU"), r.get("data", {})) if r else ("MENU", {})

def set_state(key, state, data):
    database().chat_state.update_one({"_id": key}, {"$set": {"state": state, "data": data}}, upsert=True)

def get_lang(key):
    """Chosen chat language for this conversation: 'en' (default) or 'hi'."""
    r = database().chat_state.find_one({"_id": key}, {"lang": 1})
    return (r or {}).get("lang") or "en"

def set_lang(key, lang):
    database().chat_state.update_one({"_id": key}, {"$set": {"lang": lang}}, upsert=True)

def set_utype(key, t):
    """What the visitor tapped after Hi: 'exist' (Existing Customer) or 'new' (New User). Decides which 'Your Details' block the enquiry page shows."""
    database().chat_state.update_one({"_id": key}, {"$set": {"utype": "exist" if t == "exist" else "new"}}, upsert=True)

def get_utype(key):
    r = database().chat_state.find_one({"_id": key}, {"utype": 1})
    return (r or {}).get("utype") or "new"

def ser(docs):
    """Add string 'id' to Mongo documents (for templates / URLs)."""
    out = []
    for x in docs:
        x = dict(x); x["id"] = str(x.get("_id", "")); out.append(x)
    return out