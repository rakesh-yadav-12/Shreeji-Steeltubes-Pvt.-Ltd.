"""Atlas copy of every uploaded file (MongoDB GridFS, collection 'files').

WHY: job resumes, vendor documents and admin uploads used to live ONLY on the server disk.  On Render (free plan)
the disk is wiped on every restart / redeploy, so those files vanished.  Now every file is ALSO stored in MongoDB
Atlas, and if a file is missing on disk it is fetched back from Atlas automatically (restore).

Everything here is best-effort: if Atlas is slow / unreachable the app keeps working exactly as before
(disk only) - it never raises into the request.

Keys (GridFS 'filename'):  job_resumes/<no>/resume.pdf   vendor_docs/<no>/<file>   uploads/<file>
"""
import os, re, time, logging

_fs = None
_MISS = {}                       # key -> time of last failed restore (don't hammer Atlas for files that are truly gone)
_MISS_TTL = 300


def _bucket():
    global _fs
    if _fs is None:
        import gridfs
        from db import database
        _fs = gridfs.GridFS(database(), collection="files")
    return _fs


def put(key, data, name=""):
    """Store / replace one file in Atlas. Returns True on success."""
    try:
        b = _bucket()
        for g in list(b.find({"filename": key})):
            b.delete(g._id)
        b.put(data, filename=key, orig_name=name or os.path.basename(key))
        _MISS.pop(key, None)
        return True
    except Exception:
        logging.exception("filestore.put failed for %s", key)
        return False


def put_path(key, path, name=""):
    try:
        with open(path, "rb") as fh:
            return put(key, fh.read(), name)
    except OSError:
        logging.exception("filestore.put_path failed for %s", key)
        return False


def exists(key):
    try:
        return _bucket().exists({"filename": key})
    except Exception:
        return False


def restore(key, path):
    """Make sure `path` exists on disk; if not, download it from Atlas. Returns True when the file is on disk."""
    if os.path.isfile(path):
        return True
    if time.time() - _MISS.get(key, 0) < _MISS_TTL:
        return False
    try:
        data = _bucket().get_last_version(key).read()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
        return True
    except Exception as e:
        if e.__class__.__name__ != "NoFile":
            logging.warning("filestore.restore failed for %s: %s", key, e)
        _MISS[key] = time.time()
        return False


def delete(key):
    try:
        b = _bucket()
        for g in list(b.find({"filename": key})):
            b.delete(g._id)
    except Exception:
        logging.exception("filestore.delete failed for %s", key)


def delete_prefix(prefix):
    try:
        b = _bucket()
        for g in list(b.find({"filename": {"$regex": "^" + re.escape(prefix)}})):
            b.delete(g._id)
    except Exception:
        logging.exception("filestore.delete_prefix failed for %s", prefix)
