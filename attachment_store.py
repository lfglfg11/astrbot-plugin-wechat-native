import asyncio
import hashlib
import json
import mimetypes
import os
import re
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from astrbot.api import logger
from astrbot.api.star import StarTools

from .config import DEFAULT_ENABLE_ATTACHMENTS, PLUGIN_ID, NativeConfig
from .connection_probe import identity_hash, saved_robots

SCHEMA = """
CREATE TABLE IF NOT EXISTS directories (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    visibility TEXT NOT NULL DEFAULT 'admin_only'
        CHECK(visibility IN ('admin_only', 'public', 'selected')),
    is_system INTEGER NOT NULL DEFAULT 0 CHECK(is_system IN (0, 1)),
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS attachments (
    id TEXT PRIMARY KEY,
    dir_id TEXT NOT NULL REFERENCES directories(id),
    title TEXT NOT NULL,
    filename TEXT NOT NULL,
    aliases_json TEXT NOT NULL DEFAULT '[]',
    when_to_send TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    version_note TEXT NOT NULL DEFAULT '',
    sha256 TEXT NOT NULL,
    byte_size INTEGER NOT NULL,
    mime_type TEXT NOT NULL,
    ext TEXT NOT NULL,
    file_revision INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'disabled')),
    source_kind TEXT NOT NULL CHECK(source_kind IN ('panel', 'chat')),
    source_thread TEXT,
    source_message_id TEXT,
    source_server_id TEXT,
    source_sender TEXT,
    source_time TEXT,
    archive_type TEXT,
    media_variant TEXT,
    created_by TEXT NOT NULL,
    send_count INTEGER NOT NULL DEFAULT 0,
    last_sent_at REAL,
    replaced_at REAL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);

-- Only used for selected directories.
CREATE TABLE IF NOT EXISTS directory_grants (
    dir_id TEXT NOT NULL REFERENCES directories(id) ON DELETE CASCADE,
    thread_id TEXT NOT NULL,
    created_at REAL NOT NULL,
    PRIMARY KEY(dir_id, thread_id)
);

CREATE TABLE IF NOT EXISTS library_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_attachments_dir_status ON attachments(dir_id, status);
CREATE INDEX IF NOT EXISTS idx_attachments_sha256 ON attachments(sha256);
CREATE INDEX IF NOT EXISTS idx_directory_grants_thread ON directory_grants(thread_id);
"""

_locks = {}
_init = {}
_pending = {}
_reserved = {}
BLOCKED = set(
    "exe msi bat cmd com scr pif ps1 vbs vbe js jse wsf sh dll apk dmg pkg app lnk hta reg "
    "py jar cpl chm".split()
)
MIB = 1024**2


def clean(name):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f\u202a-\u202e]', "_", name).strip(" .")
    ext = Path(name).suffix.lower().lstrip(".")
    if not ext or ext in BLOCKED or len(ext) > 20:
        raise ValueError("不支持此文件后缀")
    return name[: -(len(ext) + 1)][: 119 - len(ext)] + name[-len(ext) - 1 :], ext


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _checked_path(path):
    if path.resolve() != path:
        raise ValueError("附件库路径不可重定向")
    return path


async def library(kv, cfg, bot):
    if not cfg.enable_attachments or not bot:
        raise ValueError("请先启用附件库")
    key = hashlib.sha256(f"{identity_hash(cfg)}:{bot}".encode()).hexdigest()
    name = "attachments_" + key
    async with _init.setdefault(key, asyncio.Lock()):
        binding = await kv.get_kv_data(name, None)
        base = StarTools.get_data_dir(PLUGIN_ID).resolve() / "attachments"
        if binding and binding["path"] != str(base):
            raise ValueError("附件库位置已改变")
        store = AttachmentStore(base / key, cfg)
        uid = await asyncio.to_thread(store.open, binding, bot, cfg.account_id)
        if not binding:
            await kv.put_kv_data(name, {"path": str(base), "id": uid})
        return store


async def maintain(plugin):
    """Inspect enabled libraries at startup and collect abandoned staging files."""
    while True:
        for robot in saved_robots(plugin.context, enabled_only=True):
            if robot.get("enable_attachments", DEFAULT_ENABLE_ATTACHMENTS) is not True:
                continue
            try:
                store = await library(plugin, NativeConfig.from_dict(robot), robot["id"])
                stats = await asyncio.to_thread(store.stats, True)
                if stats["missing"]:
                    logger.warning("微信附件库有原件缺失，请检查附件管理页")
            except Exception:
                logger.warning("微信附件库检查失败，请核对机器人配置和存储目录")
        await asyncio.sleep(1800)


class AttachmentStore:
    def __init__(self, root, cfg):
        self.root = root
        self.db = root / "library.sqlite3"
        self.lock = _locks.setdefault(root, threading.RLock())
        self.max = cfg.attachment_max_mb * MIB
        self.quota = cfg.attachment_quota_mb * MIB
        self.uid = None

    @contextmanager
    def connect(self):
        with self.lock:
            db = sqlite3.connect(self.db.as_uri() + "?mode=rw", uri=True)
            db.row_factory = sqlite3.Row
            try:
                db.execute("pragma foreign_keys=on")
                db.execute("pragma synchronous=FULL")
                with db:
                    if self.uid and self.uid != self.meta(db, "library_id"):
                        raise ValueError("附件库标识不符")
                    yield db
            finally:
                db.close()

    @staticmethod
    def meta(db, k):
        return db.execute("select value from library_meta where key=?", (k,)).fetchone()[0]

    def open(self, binding, bot, account_id=None):
        with self.lock:
            for path in (
                self.db,
                self.root / "tmp",
                self.root / "blobs",
                self.root / "instance.json",
            ):
                _checked_path(path)
            fresh = not self.db.exists()
            if fresh:
                if binding or (self.root.exists() and any(self.root.iterdir())):
                    raise ValueError("附件库缺失，请检查存储目录")
                self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
                (self.root / "tmp").mkdir(mode=0o700)
                (self.root / "blobs").mkdir(mode=0o700)
                self.db.touch(mode=0o600, exist_ok=False)
            if any(
                not os.access(path, os.W_OK)
                for path in (self.db, self.root / "tmp", self.root / "blobs")
            ):
                raise ValueError("附件库不可写")
            with self.connect() as db:
                if fresh:
                    db.execute("pragma journal_mode=WAL")
                    db.executescript(SCHEMA)
                    db.executemany(
                        "insert into library_meta values(?,?)",
                        [("library_id", uuid.uuid4().hex), ("owner", self.root.name)],
                    )
                    db.execute(
                        """insert into directories(id,name,is_system,created_at,updated_at)
                         values('inbox','待整理',1,?,?)""",
                        (time.time(), time.time()),
                    )
                self.uid = self.meta(db, "library_id")
                if (
                    self.meta(db, "owner") != self.root.name
                    or binding
                    and binding["id"] != self.uid
                ):
                    raise ValueError("附件库身份不匹配")
                columns = {row["name"] for row in db.execute("pragma table_info(attachments)")}
                for key in ("source_sender", "source_time", "archive_type", "media_variant"):
                    if key not in columns:
                        db.execute(f"alter table attachments add column {key} TEXT")
                meta_path = self.root / "instance.json"
                metadata = json.dumps(
                    dict(bot_id=bot, account_id=account_id, library_id=self.uid, schema_version=1)
                )
                if not meta_path.exists() or meta_path.read_text(encoding="utf8") != metadata:
                    meta_path.write_text(metadata, encoding="utf8")
                return self.uid

    def blob(self, h):
        if not re.fullmatch("[a-f0-9]{64}", h):
            raise ValueError
        return _checked_path(self.root / "blobs" / h[:2] / h)

    def stats(self, repair=False):
        with self.connect() as db:
            used = logical = missing = orphans = 0
            refs = {}
            for h, n in db.execute("select sha256,byte_size from attachments"):
                refs[h] = n
                logical += n
            for p in (self.root / "blobs").glob("*/*"):
                _checked_path(p)
                n = p.stat().st_size
                if p.name not in refs:
                    if repair and time.time() - p.stat().st_mtime > 600:
                        try:
                            p.unlink()
                            continue
                        except PermissionError:
                            pass
                    orphans += 1
                elif refs.pop(p.name) != n:
                    missing += 1
                used += n
            reserved = 0
            for p in (self.root / "tmp").iterdir():
                if time.time() - p.stat().st_mtime > 1800 and p not in _reserved:
                    self.discard(p)
                else:
                    reserved += max(p.stat().st_size, _reserved.get(p, 0))
            return dict(
                used=used,
                logical=logical,
                missing=missing + len(refs),
                orphans=orphans,
                reserved=reserved,
                quota=self.quota,
                max=self.max,
            )

    def temp(self, size=None):
        with self.lock:
            st = self.stats()
            room = st["quota"] - st["used"] - st["reserved"]
            n = min(room, self.max) if size is None else size
            if not 0 < n <= min(room, self.max):
                raise ValueError("附件大小或配额超限")
            p = self.root / "tmp" / uuid.uuid4().hex
            p.touch(mode=0o600)
            _reserved[p] = n
            return p

    def limit(self, p):
        return _reserved[p]

    def discard(self, p):
        with self.lock:
            _pending.pop(p, None)
            _reserved.pop(p, None)
            p.unlink(missing_ok=True)

    def stage(self, p, name):
        try:
            name, ext = clean(name)
            n = p.stat().st_size
            if not 0 < n <= _reserved[p]:
                raise ValueError("文件大小不合法")
            entry = dict(
                filename=name,
                ext=ext,
                sha256=digest(p),
                byte_size=n,
                mime_type=mimetypes.guess_type(name)[0] or "application/octet-stream",
            )
            with self.lock:
                _pending[p] = entry
                _reserved.pop(p)
            return p.name
        except BaseException:
            self.discard(p)
            raise

    def staged(self, token):
        if not re.fullmatch("[a-f0-9]{32}", token):
            raise ValueError
        p = _checked_path(self.root / "tmp" / token)
        if p not in _pending or time.time() - p.stat().st_mtime > 1800:
            raise ValueError("上传已失效")
        return p, _pending[p]

    def directories(self):
        with self.connect() as db:
            out = []
            for d in db.execute("select * from directories order by is_system desc, name"):
                targets = [
                    r[0]
                    for r in db.execute(
                        "select thread_id from directory_grants where dir_id=?", (d["id"],)
                    )
                ]
                out.append(dict(d, targets=targets))
            return out

    def directory(self, v):
        now = time.time()
        i = v.get("id") or "dir_" + uuid.uuid4().hex[:12]
        name = v["name"].strip()
        desc = v.get("description", "").strip()
        vis = v.get("visibility", "admin_only")
        targets = v.get("targets", []) if vis == "selected" else []
        if (
            i in ("inbox", "all")
            or not 0 < len(name) <= 60
            or len(desc) > 300
            or not isinstance(targets, list)
            or any(not t.strip() or t.endswith("@im.chatroom") for t in targets)
        ):
            raise ValueError
        with self.connect() as db:
            if v.get("id"):
                changed = db.execute(
                    "update directories set name=?,description=?,visibility=?,updated_at=? "
                    "where id=?",
                    (name, desc, vis, now, i),
                )
                if not changed.rowcount:
                    raise ValueError("目录不存在")
            else:
                db.execute(
                    "insert into directories(id,name,description,visibility,created_at,updated_at) "
                    "values(?,?,?,?,?,?)",
                    (i, name, desc, vis, now, now),
                )
            db.execute("delete from directory_grants where dir_id=?", (i,))
            db.executemany(
                "insert into directory_grants values(?,?,?)",
                [(i, t.strip(), now) for t in set(targets)],
            )
        return i

    def remove_directory(self, i):
        if i == "inbox":
            raise ValueError
        with self.connect() as db:
            db.execute("update attachments set dir_id='inbox' where dir_id=?", (i,))
            db.execute("delete from directories where id=?", (i,))

    def _gc(self, h):
        with self.connect() as db:
            if not db.execute("select 1 from attachments where sha256=?", (h,)).fetchone():
                try:
                    self.blob(h).unlink(missing_ok=True)
                except PermissionError:
                    # A Windows reader can keep an unreferenced blob open until the next GC.
                    pass

    def delete(self, i):
        with self.lock:
            a = self.get(i)
            with self.connect() as db:
                db.execute("delete from attachments where id=?", (i,))
            self._gc(a["sha256"])

    def save(self, v, token=None, *, creator="dashboard", source=None, media_variant=None):
        now = time.time()
        with self.lock:
            old = self.get(v["id"]) if v.get("id") else {}
            a = old.copy() or dict(
                id="att_" + uuid.uuid4().hex[:8],
                dir_id="inbox",
                created_by=creator,
                created_at=now,
                source_kind="chat" if source else "panel",
                status="active",
                file_revision=0,
                aliases=[],
            )
            a["updated_at"] = now
            if token:
                p, entry = self.staged(token)
                a.update(entry)
                a.update(
                    source_kind="chat" if source else "panel",
                    source_sender=(source or {}).get("senderId"),
                    source_time=(source or {}).get("createdAt"),
                    archive_type="chat"
                    if source and (source.get("type") == 1 or source.get("chatHistory"))
                    else None,
                    media_variant=media_variant,
                    source_thread=(source or {}).get("threadId"),
                    source_message_id=(source or {}).get("id"),
                    source_server_id=(source or {}).get("serverId"),
                )
                a["file_revision"] += 1
                if old:
                    a["replaced_at"] = now
            elif not old:
                raise ValueError
            for k in (
                "title",
                "dir_id",
                "status",
                "filename",
                "version_note",
                "summary",
                "when_to_send",
                "aliases",
            ):
                if k in v:
                    a[k] = v[k]
            name, ext = clean(a["filename"])
            if ext != a["ext"] or not a["title"].strip():
                raise ValueError
            a["filename"] = name
            for k, n in dict(title=80, version_note=60, when_to_send=300, summary=400).items():
                if len(a.get(k, "")) > n:
                    raise ValueError
            aliases = a.pop("aliases")
            if (
                not isinstance(aliases, list)
                or len(aliases) > 8
                or any(not isinstance(t, str) or len(t) > 30 for t in aliases)
            ):
                raise ValueError
            a["aliases_json"] = json.dumps(aliases, ensure_ascii=False)
            st = self.stats() if token else None
            if token and (st["used"] + st["reserved"] > self.quota or a["byte_size"] > self.max):
                raise ValueError
            with self.connect() as db:
                if old:
                    fields = ",".join(f"{k}=:{k}" for k in a)
                    db.execute(f"update attachments set {fields} where id=:id", a)
                else:
                    db.execute(f"insert into attachments({','.join(a)}) values(:{',:'.join(a)})", a)
                if token:
                    dest = self.blob(a["sha256"])
                    dest.parent.mkdir(exist_ok=True, mode=0o700)
                    if (
                        dest.exists()
                        and dest.stat().st_size == a["byte_size"]
                        and digest(dest) == a["sha256"]
                    ):
                        p.unlink()
                    else:
                        os.replace(p, dest)
                    _pending.pop(p)
            if token and old:
                self._gc(old["sha256"])
            return self.get(a["id"])

    def verify(self, a):
        p = self.blob(a["sha256"])
        if (
            p.stat().st_size != a["byte_size"]
            or digest(p) != a["sha256"]
            or clean(a["filename"])[1] != a["ext"]
        ):
            raise ValueError("原件损坏")
        return p

    def rows(self, thread=None, admin=False, i=None):
        sql = "select * from attachments where 1=1"
        if thread is not None:
            sql += " and status='active'"
            if not admin:
                sql += """ and dir_id in (select id from directories where visibility='public'
                 or (visibility='selected' and id in (select dir_id from directory_grants
                 where thread_id=:thread)))"""
        if i:
            sql += " and id=:i"
        with self.connect() as db:
            rows = []
            for r in db.execute(sql + " order by updated_at desc,id", dict(thread=thread, i=i)):
                a = dict(r)
                a["aliases"] = json.loads(a.pop("aliases_json"))
                rows.append(a)
            return rows

    def get(self, i, thread=None, admin=False):
        if not i or not (rows := self.rows(thread, admin, i)):
            raise ValueError("附件不可用")
        return rows[0]

    def sent(self, i):
        with self.connect() as db:
            db.execute(
                "update attachments set send_count=send_count+1,last_sent_at=? where id=?",
                (time.time(), i),
            )

    def search(self, thread, admin, query="", dir_id="", limit=0, offset=0):
        if type(limit) is not int or not 0 <= limit <= 12 or type(offset) is not int or offset < 0:
            raise ValueError
        with self.lock:
            dirs = {d["id"]: d for d in self.directories()}
            rows = self.rows(thread, admin)
        scores = []
        counts = {}
        words = query.casefold().split()
        for a in rows:
            d = dirs[a["dir_id"]]
            if dir_id and dir_id != d["id"]:
                continue
            fields = [
                a["title"],
                " ".join(a["aliases"]),
                a["when_to_send"],
                a["filename"],
                a["summary"],
                d["name"],
                d["description"],
            ]
            score = sum(
                (7 - j)
                * (
                    2
                    if w in f.casefold()
                    else int(any(w[k : k + 2] in f.casefold() for k in range(len(w) - 1)))
                )
                for j, f in enumerate(fields)
                for w in words
            )
            if words and not score:
                continue
            counts[d["id"]] = counts.get(d["id"], 0) + 1
            scores.append((score, a))
        scores.sort(key=lambda r: -r[0])
        size = limit or (12 if not words and not dir_id and len(scores) <= 12 else 8)
        items = [
            {
                k: a[k]
                for k in (
                    "id",
                    "dir_id",
                    "title",
                    "filename",
                    "aliases",
                    "when_to_send",
                    "version_note",
                    "byte_size",
                    "file_revision",
                )
            }
            for _, a in scores[offset : offset + size]
        ]
        return dict(
            items=items,
            total=len(scores),
            directories=[
                dict(
                    dir_id=i,
                    name=dirs[i]["name"],
                    description=dirs[i]["description"],
                    visible_count=n,
                )
                for i, n in counts.items()
            ],
        )
