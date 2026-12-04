# MongoDB Atlas - kya kahan save hota hai

Database naam = `.env` ka `MONGO_DB` (abhi: **srj_bot**). Atlas > Browse Collections me isi naam ka database dikhega.

| Data | Collection |
|---|---|
| Enquiry | `enquiries` |
| Customer (existing / new) | `customers` |
| Website user (login) | `users` |
| Job applications | `jobs` |
| Vendor registrations | `vendors` |
| Contact details | `contacts` |
| Admin | `admins` |
| Admin uploaded documents (list) | `documents` |
| Chat state / counters / settings / GST cache | `chat_state`, `counters`, `settings`, `gst_cache`, `hidden_files` |
| **Files** (resume PDF, vendor documents, admin uploads) | `files.files` + `files.chunks` (GridFS) |

## Naya kya hai
- `filestore.py` - har resume / vendor document / admin upload ab **Atlas me bhi** save hota hai.
  Render restart ya redeploy par disk saaf ho jaye to file **apne-aap Atlas se wapas** aa jati hai.
- `atlas_sync.py` - connection + write check, sab collections ke count, indexes, aur purani local files ko Atlas me upload.
- `db.py` - `jobs.no`, `vendors.no` par unique index + `documents.category` index.

## Ek baar chalao (apne PC par)
```
pip install -r requirements.txt
python atlas_sync.py
```
Output me "Write test: OK" aana chahiye. Agar FAILED aaye:
1. Atlas > Database Access > user ko **Read and write to any database** do.
2. Atlas > Network Access > `0.0.0.0/0` add karo (Render ke liye zaruri).
3. Password me special character (`@ : / ?`) ho to URL-encode karo.

Render par bhi **Environment** me wahi `MONGO_URI` aur `MONGO_DB` daalna zaruri hai (`.env` git me nahi jata).
