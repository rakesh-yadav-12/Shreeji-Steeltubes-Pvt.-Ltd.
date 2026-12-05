"""
backfill_documents.py
----------------------
ONE-TIME helper: 'uploads/' folder me jo files physically maujood hain unme se
jin ki 'documents' collection (MongoDB) me entry missing hai, unko register karta hai -
taaki wo website ke Resources / Gallery section me dikhne lagein.

YE SCRIPT KAHAN CHALANA HAI:
  Apne srj_whatsapp_bot project ke andar (jahan .env, db.py, uploads/ folder maujood hain),
  wahi se chalao - kyunki isko MongoDB Atlas (MONGO_URI) tak pahunch chahiye.

CHALANE KA TARIKA:
  1) Pehle isse srj_whatsapp_bot folder me copy karo (jahan app.py hai, wahi).
  2) DRY RUN (kuch bhi database me nahi likhega, sirf dikhayega kya hoga):
         python backfill_documents.py
  3) Sab theek lage to actually database me likhne ke liye:
         python backfill_documents.py --apply

CATEGORY MAPPING (neeche FILE_CATEGORY dict me) maine filename dekh kar tay ki hai.
Agar koi file ki category galat lagti hai to neeche dict me usko edit kar do, phir --apply chalao.
Already jo files 'documents' collection me registered hain (filename match) unhe SKIP kar dega -
isliye ise dobara chalane se duplicate entries nahi banengi.

NOTE: 'Shreeji_Company_Catalogue.pdf' ko jaan-boojh kar SKIP kiya hai, kyunki bot.py me
HIDDEN_DOCS list me ye naam already hamesha ke liye hidden rakha gaya hai (company policy).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UPLOADS_DIR = os.path.join(HERE, "uploads")

# filename (uploads/ me jaisa hai waisa hi) -> category
# valid categories: catalogue, datasheet, certificate, awards, documents, godown, office
FILE_CATEGORY = {
    # --- Office gallery photos (catalog/office/ folder khaali hai, ye wahi photos lagti hain) ---
    "1.jpg.jpeg": "office", "2.jpg.jpeg": "office", "3.jpg.jpeg": "office", "4.jpg.jpeg": "office",
    "5.jpg.jpeg": "office", "6.jpg.jpeg": "office", "7.jpg.jpeg": "office", "8.jpg.jpeg": "office",
    "9.jpg.jpeg": "office", "10.jpg.jpeg": "office", "11.jpg.jpeg": "office", "12.jpg.jpeg": "office",
    "13.jpg.jpeg": "office", "14.jpg.jpeg": "office",

    # --- Catalogue ---
    "SSTPVT_CATALOGUE.pdf": "catalogue",
    # "Shreeji_Company_Catalogue.pdf" -> jaan-boojh kar include NAHI kiya (hamesha hidden rehta hai)

    # --- Certificates ---
    "CEO_Insights_Leaders_in_Mining_Metals_June_2024_Magazine.pdf": "certificate",
    "CEO_Insights_Top10_Certificate.pdf": "certificate",
    "Hi-Tech_Pipes_Partnership_Certificate.pdf": "certificate",
    "Hitech_Saw_Dealership_Certificate.pdf": "certificate",
    "Jindal_Pipes_Distributor_Certificate.pdf": "certificate",
    "MSL_Authorized_Distributor_Certificate.pdf": "certificate",
    "Tata_Steel_Congratulations_Letter.pdf": "certificate",
    "Tata_Structura_Distributor_Letter.pdf": "certificate",

    # --- Awards ---
    "Hitech_Saw_Highest_Lifting_Plaque.pdf": "awards",

    # --- General company documents ---
    "PAN_CARD.pdf": "documents",
    "SSPVTLTD_-_PAN_CARD.pdf": "documents",   # duplicate of PAN_CARD.pdf - dono add ho rahe hain, chaho to Admin panel se ek hata dena
    "SSPVTLTD-_BANK_DETAILS.pdf": "documents",
    "SSPVTLTD-_GST_CERTIFICATE.pdf": "documents",
    "UDYAM_CERTIFICATE_PDF.pdf": "documents",
}


def title_from_filename(fn):
    base = os.path.splitext(fn)[0]
    base = os.path.splitext(base)[0] if base.lower().endswith(".jpg") else base  # "1.jpg.jpeg" -> "1"
    return base.replace("_", " ").replace("-", " ").strip()


def main():
    apply = "--apply" in sys.argv
    sys.path.insert(0, HERE)
    import db   # project's own db.py (reads MONGO_URI from .env)

    database = db.database()
    existing = {d.get("filename") for d in database.documents.find({}, {"filename": 1})}

    print("MongoDB  :", database.name)
    print("Uploads  :", UPLOADS_DIR)
    print("Mode     :", "APPLY (likhega)" if apply else "DRY RUN (kuch nahi likhega)")
    print()

    to_add = []
    for fn, cat in FILE_CATEGORY.items():
        path = os.path.join(UPLOADS_DIR, fn)
        if not os.path.isfile(path):
            print(f"  [SKIP - file missing on disk] {fn}")
            continue
        if fn in existing:
            print(f"  [SKIP - already in database]  {fn}")
            continue
        to_add.append((fn, cat))

    # warn about any uploads/ files that are not in our mapping at all (new / unknown files)
    known = set(FILE_CATEGORY) | {"Shreeji_Company_Catalogue.pdf"}
    for fn in sorted(os.listdir(UPLOADS_DIR)):
        if fn.startswith(".") or not os.path.isfile(os.path.join(UPLOADS_DIR, fn)):
            continue
        if fn not in known:
            print(f"  [NOTE - not in mapping, ignored] {fn}  <- isko FILE_CATEGORY dict me khud add karo agar chahiye")

    print(f"\n{len(to_add)} file(s) {'add ki jayengi' if apply else 'add hoti (dry run)'}:")
    for fn, cat in to_add:
        print(f"   + [{cat:11s}] {fn}  (title: {title_from_filename(fn)!r})")

    if not apply:
        print("\nKuch bhi database me nahi likha gaya (dry run). Sab theek lage to:")
        print("    python backfill_documents.py --apply")
        return

    n = 0
    for fn, cat in to_add:
        database.documents.insert_one({"category": cat, "title": title_from_filename(fn), "filename": fn})
        n += 1
    print(f"\nDone: {n} document(s) database me add ho gaye.")
    print("Website par turant dikhega (page refresh / cache clear karo agar turant na dikhe).")


if __name__ == "__main__":
    main()
