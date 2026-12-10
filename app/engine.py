"""Index + ค้นหา (M1: keyword/BM25 ภาษาไทย บน SQLite FTS5 + M2: vector embeddings)"""
import os, re, sqlite3, string, json
from pythainlp.tokenize import word_tokenize
from pythainlp.util import normalize
from pythainlp.corpus import thai_stopwords
from readers import SUPPORTED, UNSUPPORTED, read_file
from dates import find_dates

SCHEMA_VERSION = 6  # v2: spans  v3: files.note  v4: ตัด ฯ  v5: รองรับ .docx/.pdf  v6: embeddings table
MAX_FILES = 5000         # เพดานจำนวนไฟล์
MAX_ROWS = 500_000       # เพดานจำนวนแถวรวมทุกไฟล์
MAX_TEXT_MB = 50         # ไฟล์ข้อความใหญ่กว่านี้ข้าม (มักเป็นไฟล์ log)

# M2: Vector embeddings (lazy load — โหลดเมื่อใช้ครั้งแรก)
_EMBED_MODEL = None
def _get_embed_model():
    global _EMBED_MODEL
    if _EMBED_MODEL is None:
        try:
            from sentence_transformers import SentenceTransformer
            _EMBED_MODEL = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
        except Exception as e:
            print(f"[WARN] sentence-transformers not available: {e}")
            return None
    return _EMBED_MODEL

def _encode(text: str):
    """Encode text to vector (returns None if model not available)"""
    model = _get_embed_model()
    if model is None:
        return None
    return model.encode(text, normalize_embeddings=True).tolist()


def friendly_error(e):
    n = type(e).__name__
    if n == "ScannedPDF":
        return "เป็น PDF แบบภาพสแกน (ไม่มีข้อความ) ยังอ่านไม่ได้"
    if n == "PackageNotFoundError":
        return "ไฟล์ Word เสีย หรือติดรหัสผ่าน"
    if isinstance(e, PermissionError) and "PDF" in str(e):
        return "PDF ติดรหัสผ่าน (เอารหัสออกก่อน)"
    if n in ("BadZipFile", "InvalidFileException"):
        return "ไฟล์เสีย หรือติดรหัสผ่าน (ถ้ามีรหัส ให้เอารหัสออกก่อน)"
    if isinstance(e, PermissionError):
        return "เปิดไฟล์ไม่ได้ (ไม่มีสิทธิ์อ่าน หรือไฟล์ถูกล็อก)"
    if isinstance(e, MemoryError):
        return "ไฟล์ใหญ่เกินไป"
    return f"อ่านไม่ได้ ({n})"

PUNCT = set(string.punctuation) | set("“”‘’•…–—|")
STOP = set(thai_stopwords()) | {
    "อะไร", "ไหน", "เท่าไหร่", "เท่าไร", "กี่", "ไหม", "มั้ย", "คือ", "ครับ", "ค่ะ", "คะ",
    "บ้าง", "ยังไง", "อย่างไร", "หน่อย", "ขอ", "หา", "ช่วย",
    "what", "is", "the", "how", "many", "much", "of", "a", "an", "which", "who", "where",
}


def tokenize(text: str):
    t = normalize(text).lower()
    t = re.sub(r"(?<=\d),(?=\d{3})", "", t)            # 10,900 → 10900
    t = t.replace("ฯ", "")                               # กรุงเทพฯ → กรุงเทพ
    toks = [w.strip() for w in word_tokenize(t, engine="newmm", keep_whitespace=False)]
    toks = [w for w in toks if w and not all(ch in PUNCT for ch in w)]
    # เบอร์โทร / ตัวเลขยาวที่มีขีดหรือเว้นวรรค → เพิ่มแบบตัวเลขล้วน
    toks += [re.sub(r"\D", "", m) for m in re.findall(r"\d[\d\- ]{5,}\d", t)]
    # รหัสแบบ RP-2611-001, P-1001, CSMAT-01.3 → เพิ่มแบบไม่มีขีด/จุด
    toks += [m.replace("-", "").replace(".", "") for m in re.findall(r"[a-z0-9]+(?:[-.][a-z0-9]+)+", t)]
    return toks


class Engine:
    def __init__(self, data_dir, db_path):
        self.data_dir = os.path.abspath(data_dir)
        self.db = sqlite3.connect(db_path, check_same_thread=False)  # ใช้กับเว็บเซิร์ฟเวอร์ (มี lock คุมอยู่)
        if self.db.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
            self.db.executescript("DROP TABLE IF EXISTS files; DROP TABLE IF EXISTS chunks; DROP TABLE IF EXISTS fts; DROP TABLE IF EXISTS spans;")
            self.db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")  # โครงสร้างเปลี่ยน → อ่านไฟล์ใหม่ทั้งหมด
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, mtime REAL, size INTEGER, chunks INTEGER, error TEXT, note TEXT);
        CREATE TABLE IF NOT EXISTS chunks(id INTEGER PRIMARY KEY, path TEXT, sheet TEXT, row INTEGER,
                                          kind TEXT, context TEXT, text TEXT);
        CREATE INDEX IF NOT EXISTS chunks_path ON chunks(path);
        CREATE TABLE IF NOT EXISTS spans(chunk_id INTEGER, d1 TEXT, d2 TEXT);
        CREATE INDEX IF NOT EXISTS spans_d ON spans(d1, d2);
        CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(tok, tokenize='unicode61 remove_diacritics 0');
        CREATE TABLE IF NOT EXISTS embeddings(chunk_id INTEGER PRIMARY KEY, vec TEXT);
        """)

    # ---------- indexing ----------
    def scan(self):
        found = {}
        for root, _, files in os.walk(self.data_dir):
            for name in files:
                ext = os.path.splitext(name)[1].lower()
                if name.startswith("~$") or (ext not in SUPPORTED and ext not in UNSUPPORTED):
                    continue  # ~$ = ไฟล์ล็อกตอน Excel เปิดค้าง / นามสกุลอื่นไม่สนใจ
                full = os.path.join(root, name)
                try:
                    st = os.stat(full)
                except OSError:
                    continue
                found[os.path.relpath(full, self.data_dir)] = (full, st.st_mtime, st.st_size)
        return found

    def _remove(self, rel):
        ids = [r[0] for r in self.db.execute("SELECT id FROM chunks WHERE path=?", (rel,))]
        self.db.executemany("DELETE FROM fts WHERE rowid=?", [(i,) for i in ids])
        self.db.executemany("DELETE FROM spans WHERE chunk_id=?", [(i,) for i in ids])
        self.db.executemany("DELETE FROM embeddings WHERE chunk_id=?", [(i,) for i in ids])
        self.db.execute("DELETE FROM chunks WHERE path=?", (rel,))
        self.db.execute("DELETE FROM files WHERE path=?", (rel,))

    def _save_file(self, rel, mtime, size, n, err=None, note=None):
        self.db.execute("INSERT INTO files VALUES(?,?,?,?,?,?)", (rel, mtime, size, n, err, note))

    def index(self, log=print, progress=None):
        """อ่านเฉพาะไฟล์ใหม่/ที่เปลี่ยน + บังคับเพดาน  progress(done, total, rel, rows)"""
        found = self.scan()
        known = {r[0]: (r[1], r[2]) for r in self.db.execute("SELECT path, mtime, size FROM files")}
        # ไฟล์ที่เคยอ่านไม่ได้/ถูกข้าม ให้ลองใหม่ทุกครั้ง (เช่น ผู้ใช้ปิด Excel ที่ล็อกไฟล์ไว้แล้ว)
        retry = {r[0] for r in self.db.execute("SELECT path FROM files WHERE error IS NOT NULL OR note LIKE 'ข้าม%'")}
        stats = {"new_or_changed": 0, "unchanged": 0, "removed": 0, "errors": 0, "skipped": 0,
                 "unsupported": 0, "partial": 0}
        for rel in set(known) - set(found):
            self._remove(rel); stats["removed"] += 1; log(f"ลบออกจาก index: {rel}")
        items = sorted(found.items())
        supported = [x for x in items if os.path.splitext(x[0])[1].lower() in SUPPORTED]
        allowed = {rel for rel, _ in supported[:MAX_FILES]}
        # แถวที่มีอยู่แล้วของไฟล์ที่ไม่เปลี่ยน นับรวมเพดานด้วย
        rows = sum(r[0] or 0 for r in self.db.execute("SELECT chunks FROM files"))
        todo = [(rel, v) for rel, v in items if rel in retry or known.get(rel) != (v[1], v[2])]
        stats["unchanged"] = len(items) - len(todo)
        for done, (rel, (full, mtime, size)) in enumerate(todo, 1):
            if progress:
                progress(done - 1, len(todo), rel, rows)
            self._remove(rel)
            ext = os.path.splitext(rel)[1].lower()
            if ext in UNSUPPORTED:
                self._save_file(rel, mtime, size, 0, note=UNSUPPORTED[ext]); stats["unsupported"] += 1; continue
            if rel not in allowed:
                self._save_file(rel, mtime, size, 0, note=f"ข้าม: เกินเพดาน {MAX_FILES:,} ไฟล์"); stats["skipped"] += 1; continue
            budget = MAX_ROWS - rows
            if budget <= 0:
                self._save_file(rel, mtime, size, 0, note=f"ข้าม: เกินเพดาน {MAX_ROWS:,} แถว"); stats["skipped"] += 1; continue
            if ext in (".txt", ".md") and size > MAX_TEXT_MB * 1024 * 1024:
                self._save_file(rel, mtime, size, 0, note=f"ข้าม: ไฟล์ข้อความใหญ่เกิน {MAX_TEXT_MB} MB"); stats["skipped"] += 1; continue
            err = note = None
            try:
                chunks = read_file(full, rel, limit=budget + 1)
            except Exception as e:  # ไฟล์เสีย/ล็อก ไม่ให้ทั้งระบบพัง
                chunks, err = [], friendly_error(e)
                stats["errors"] += 1
            if len(chunks) > budget:
                chunks = chunks[:budget]; stats["partial"] += 1
                note = f"อ่านแค่ {budget:,} แถวแรก (ถึงเพดาน {MAX_ROWS:,} แถว)"
            for k, c in enumerate(chunks):
                if progress and k % 1000 == 0 and k:
                    progress(done - 1, len(todo), rel, rows + k)   # ไฟล์ใหญ่: อัปเดตจำนวนแถวระหว่างอ่าน
                cur = self.db.execute(
                    "INSERT INTO chunks(path,sheet,row,kind,context,text) VALUES(?,?,?,?,?,?)",
                    (c.path, c.sheet, c.row, c.kind, c.context, c.text))
                toks = tokenize(f"{c.sheet} {c.context} {c.text}")
                self.db.execute("INSERT INTO fts(rowid, tok) VALUES(?,?)", (cur.lastrowid, " ".join(toks)))
                ds = find_dates(c.text)
                if ds:  # เก็บช่วงวันที่ของแถว (วันแรก-วันสุดท้าย) ไว้ค้นแบบ "วันที่ X มีอะไรบ้าง"
                    self.db.execute("INSERT INTO spans VALUES(?,?,?)",
                                    (cur.lastrowid, min(ds).isoformat(), max(ds).isoformat()))
                # M2: สร้าง embedding (ถ้ามี sentence-transformers)
                vec = _encode(f"{c.sheet} {c.context} {c.text}")
                if vec is not None:
                    self.db.execute("INSERT INTO embeddings VALUES(?,?)", (cur.lastrowid, json.dumps(vec)))
            rows += len(chunks)
            self._save_file(rel, mtime, size, len(chunks), err, note)
            stats["new_or_changed"] += 1
            log(f"{'⚠️ ' + err if err else 'อ่านแล้ว'}: {rel} ({len(chunks)} ชิ้น){' — ' + note if note else ''}")
            if done % 20 == 0:
                self.db.commit()
        self.db.commit()
        stats["rows"] = rows
        if progress:
            progress(len(todo), len(todo), "", rows)
        return stats

    # ---------- search ----------
    def search(self, query, k=5):
        """Hybrid search: keyword (BM25) + semantic (vector cosine similarity) + fallback LIKE + filename priority"""
        q = [t for t in tokenize(query) if t not in STOP] or tokenize(query)
        q = list(dict.fromkeys(q))
        if not q:
            return []

        # M1: BM25 keyword search
        match = " OR ".join('"' + t.replace('"', '""') + '"' for t in q)
        
        # NEW: ถ้า query มีคำว่า "ราคา" → ดึง chunk ที่มีข้อมูลราคาโดยตรง (ก่อน FTS)
        query_lower = query.lower()
        prioritize_price = any(w in query_lower for w in ['ราคา', 'price', 'srp', 'vat'])
        
        if prioritize_price:
            # ดึง chunk ที่มีข้อมูลราคา (Dealer Ex.Vat, SRP, Vat) จาก DB
            price_rows = self.db.execute(
                "SELECT id FROM chunks WHERE (text LIKE '%Dealer Ex.Vat%' OR text LIKE '%SRP%' OR text LIKE '%Vat%') LIMIT 50"
            ).fetchall()
            if price_rows:
                # ใช้ price_rows เป็น rows เลย (ไม่ใช้ FTS)
                rows = [(r[0], 0.0, "") for r in price_rows[:k]]
            else:
                rows = self.db.execute(
                    "SELECT rowid, bm25(fts), tok FROM fts WHERE fts MATCH ? ORDER BY bm25(fts) LIMIT 100", (match,)
                ).fetchall()
        else:
            rows = self.db.execute(
                "SELECT rowid, bm25(fts), tok FROM fts WHERE fts MATCH ? ORDER BY bm25(fts) LIMIT 100", (match,)
            ).fetchall()
        
        # NEW: Extract filenames from query and prioritize them
        # ถ้ามีชื่อไฟล์ใน query (เช่น "comset", "การเงิน") → ให้ prioritize ไฟล์นั้น
        query_lower = query.lower()
        filename_priorities = {}  # bonus score ต่อคำที่เจอ
        
        # จับทั้งชื่อไฟล์เต็ม (comset test.xlsx) และคำก่อนหน้านามสกุล (comset test)
        possible_files = re.findall(r'([a-zA-Z0-9-]+(?: [a-zA-Z0-9-]+)*\.(?:xlsx|xls|csv|txt|docx|pdf))', query_lower)
        for f in possible_files:
            stem = f.rsplit('.', 1)[0]  # ตัดนามสกุลออก เช่น "comset test"
            filename_priorities[stem] = 2.0  # bonus สูงสำหรับไฟล์ที่ระบุชื่อตรงๆ
        
        # Fallback: ถ้าไม่มีนามสกุลให้จับ แต่มีคำที่อาจเป็นชื่อไฟล์ (เช่น "comset" เฉยๆ)
        # ให้ scan หาไฟล์ที่มี stem ตรงกับคำใดคำหนึ่งใน query
        if not filename_priorities:
            # แยกคำจาก query แล้วเช็คว่ามีไฟล์ไหนที่ชื่อตรงกัน
            query_words = re.findall(r'[a-zA-Z0-9-]+', query_lower)
            all_paths = set()
            for (path,) in self.db.execute("SELECT DISTINCT path FROM chunks"):
                all_paths.add(path)
            
            for word in query_words:
                if len(word) < 3:  # ข้ามคำสั้นๆ เช่น "ใน", "มี"
                    continue
                # เช็คว่ามีไฟล์ไหนที่ชื่อมีคำนี้
                for path in all_paths:
                    basename = os.path.basename(path).lower()
                    if word in basename:
                        filename_priorities[word] = 1.5  # bonus น้อยลงเพราะไม่แน่ใจ
        
        # NEW: ถ้า query มีคำว่า "ราคา" → prioritize chunk ที่มีข้อมูลราคา (Dealer Ex.Vat, SRP)
        query_lower = query.lower()
        prioritize_price = any(w in query_lower for w in ['ราคา', 'price', 'srp', 'vat'])
        
        if prioritize_price:
            # ลองดึง chunk ที่มีข้อมูลราคาโดยตรง (จาก DB)
            price_chunks = self.db.execute(
                "SELECT id FROM chunks WHERE (text LIKE '%Dealer Ex.Vat%' OR text LIKE '%SRP%' OR text LIKE '%Vat%') LIMIT 50"
            ).fetchall()
            if price_chunks:
                # ใช้ rowid เหล่านี้เป็น base แทน FTS match
                like_rows = price_chunks
        
        # Fallback: ถ้า query มีรูปแบบรหัส (เช่น CSMAT-01.3) → ลอง LIKE query ด้วย raw text ก่อน
        # เพราะ tokenizer อาจตัดรหัสพวกนี้ออกแล้วไม่ match กับ FTS5 index
        raw_query = query.strip()
        # ดึงรหัสที่มี - หรือ . ออกมา (เช่น CSMAT-01.3, RP-2611-001)
        code_pattern = r'[a-zA-Z0-9]+(?:[-\.][a-zA-Z0-9]+)+'
        codes = re.findall(code_pattern, raw_query)
        
        fts_rows = []
        like_rows = []
        
        # NEW: ถ้า query มีคำว่า "ราคา" → ดึง chunk ที่มีข้อมูลราคาโดยตรง (ก่อน FTS)
        query_lower = query.lower()
        prioritize_price = any(w in query_lower for w in ['ราคา', 'price', 'srp', 'vat'])
        
        if prioritize_price:
            # ดึง chunk ที่มีข้อมูลราคา (Dealer Ex.Vat, SRP, Vat) จาก DB
            price_rows = self.db.execute(
                "SELECT id FROM chunks WHERE (text LIKE '%Dealer Ex.Vat%' OR text LIKE '%SRP%' OR text LIKE '%Vat%') LIMIT 50"
            ).fetchall()
            if price_rows:
                like_rows = [(r[0],) for r in price_rows]  # ใช้เป็น base
        
        # Fallback: ถ้า query มีรูปแบบรหัส (เช่น CSMAT-01.3) → ลอง LIKE query ด้วย raw text ก่อน
        # เพราะ tokenizer อาจตัดรหัสพวกนี้ออกแล้วไม่ match กับ FTS5 index
        raw_query = query.strip()
        # ดึงรหัสที่มี - หรือ . ออกมา (เช่น CSMAT-01.3, RP-2611-001)
        code_pattern = r'[a-zA-Z0-9]+(?:[-\.][a-zA-Z0-9]+)+'
        codes = re.findall(code_pattern, raw_query)
        
        if codes:
            # มีรหัสใน query → ลอง LIKE แต่ละรหัส (exact match ก่อน)
            for code in codes:
                code_rows = self.db.execute(
                    "SELECT rowid FROM chunks WHERE text LIKE ? LIMIT 100",
                    (f"%{code}%",)
                ).fetchall()
                if code_rows:
                    # merge code_rows เข้ากับ like_rows เดิม (ถ้ามี) แทนที่จะ override
                    like_ids = {r[0] for r in like_rows}
                    for (rid,) in code_rows:
                        if rid not in like_ids:
                            like_rows.append((rid,))
                            like_ids.add(rid)
                    # เสริมด้วย FTS5 (เพื่อได้ context มากขึ้น)
                    fts_match = " OR ".join('"' + t.replace('"', '""') + '"' for t in q)
                    fts_extra = self.db.execute(
                        "SELECT rowid FROM fts WHERE fts MATCH ? ORDER BY bm25(fts) LIMIT ?",
                        (fts_match, 50)
                    ).fetchall()
                    for (rid,) in fts_extra:
                        if rid not in like_ids:
                            like_rows.append((rid,))
                            like_ids.add(rid)
                    # ใช้ combined results
                    rows = [(r[0], 0.0, code) for r in like_rows[:k]]
                    break
            else:
                # ไม่เจอรหัสอะไรเลยจาก LIKE → กลับไปใช้ FTS5
                fts_rows = rows
        else:
            # ไม่มี codes ใน query → ถ้ามี like_rows (จาก prioritize_price) ให้ใช้เลย
            # ถ้าไม่มี → ใช้ FTS5 แทน
            if not like_rows:
                fts_rows = rows
        keyword_scores = {}
        for rid, bm, tok in rows:
            have = set(tok.split())
            cover = sum(1 for t in q if t in have) / len(q)
            keyword_scores[rid] = -bm * (0.2 + cover ** 2)

        # M2: Semantic search (vector cosine similarity)
        semantic_scores = {}
        q_vec = _encode(query)
        if q_vec is not None:
            import numpy as np
            q_arr = np.array(q_vec)
            # โหลด embeddings ทั้งหมด (batch)
            emb_rows = self.db.execute("SELECT chunk_id, vec FROM embeddings LIMIT 10000").fetchall()
            for cid, vec_json in emb_rows:
                try:
                    v = np.array(json.loads(vec_json))
                    sim = float(np.dot(q_arr, v) / (np.linalg.norm(q_arr) * np.linalg.norm(v) + 1e-8))
                    semantic_scores[cid] = sim
                except Exception:
                    pass

        # Hybrid scoring: รวม BM25 + cosine similarity
        all_ids = set(keyword_scores) | set(semantic_scores)
        final_scores = []
        for rid in all_ids:
            kw = keyword_scores.get(rid, 0.0)
            sem = semantic_scores.get(rid, 0.0)
            # weighted sum: 60% keyword + 40% semantic
            final = 0.6 * kw + 0.4 * sem
            final_scores.append((final, rid))

        final_scores.sort(reverse=True)
    
        # Diversity penalty: ไม่ให้ไฟล์เดียวกันครองทุก slot + filename priority bonus
        from collections import Counter
        path_counts = Counter()
        diverse_scores = []
        for score, rid in final_scores:
            # ดึง path ของ chunk นี้
            path_row = self.db.execute("SELECT path FROM chunks WHERE id=?", (rid,)).fetchone()
            path = path_row[0] if path_row else "unknown"
            
            # NEW: ถ้า filename ตรงกับ query → เพิ่ม bonus score
            bonus = 0.0
            for fname in filename_priorities:
                if fname.lower() in path.lower():
                    bonus += filename_priorities[fname]
            
            adjusted_score = score + bonus
            
            # ถ้าไฟล์นี้มีเกิน 2 slots แล้ว → ลดคะแนนลง 50%
            # (ไม่ลงโทษไฟล์ที่ผู้ใช้ระบุชื่อใน query)
            is_named = any(fname.lower() in path.lower() for fname in filename_priorities)
            if path_counts[path] >= 2 and not is_named:
                adjusted_score *= 0.5
            
            path_counts[path] += 1
            diverse_scores.append((adjusted_score, rid))
    
        diverse_scores.sort(reverse=True)
        return [self._chunk(rid, round(score, 3), 0.0) for score, rid in diverse_scores[:k]]

    def match_stats(self, query, cap=5000):
        """นับว่าในไฟล์มีกี่แถวที่ตรงกับคำถาม "พอๆ กับแถวที่ดีที่สุด" → ใช้เตือนเมื่อแสดงไม่ครบ"""
        q = list(dict.fromkeys([t for t in tokenize(query) if t not in STOP] or tokenize(query)))
        if not q:
            return 0.0, 0
        match = " OR ".join('"' + t.replace('"', '""') + '"' for t in q)
        covers = [sum(1 for t in q if t in set(tok.split())) / len(q)
                  for (tok,) in self.db.execute("SELECT tok FROM fts WHERE fts MATCH ? LIMIT ?", (match, cap))]
        if not covers:
            return 0.0, 0
        best = max(covers)
        return best, sum(1 for c in covers if c >= best)

    def _chunk(self, rid, score=0.0, cover=0.0):
        path, sheet, row, kind, ctx, text = self.db.execute(
            "SELECT path, sheet, row, kind, context, text FROM chunks WHERE id=?", (rid,)).fetchone()
        return {"id": rid, "score": score, "coverage": cover, "path": path, "sheet": sheet,
                "row": row, "kind": kind, "context": ctx, "text": text}

    def date_hits(self, d, limit=6):
        """แถวที่ช่วงวันที่ครอบวันที่ d (เช่น โปรโมชั่น/กิจกรรมที่จัดอยู่ในวันนั้น)"""
        iso = d.isoformat()
        rows = self.db.execute("SELECT chunk_id FROM spans WHERE d1<=? AND d2>=? LIMIT ?", (iso, iso, limit)).fetchall()
        return [self._chunk(r[0]) for r in rows]

    def file_list(self):
        return [r[0] for r in self.db.execute("SELECT path FROM files WHERE error IS NULL AND chunks > 0 ORDER BY path")]

    def neighbors(self, r, span=1):
        """ข้อความบรรทัดข้างเคียง (เฉพาะ TXT) ให้ AI เห็นบริบทรอบคำตอบ"""
        if r["kind"] == "page" and r.get("id"):   # PDF: เอาบรรทัดก่อน/หลังในหน้าเดียวกัน
            rows = self.db.execute(
                "SELECT text FROM chunks WHERE path=? AND row=? AND id BETWEEN ? AND ? ORDER BY id",
                (r["path"], r["row"], r["id"] - span, r["id"] + span)).fetchall()
            return "\n".join(x[0] for x in rows) or r["text"]
        if r["kind"] not in ("line", "para"):
            return r["text"]
        rows = self.db.execute(   # kind=? กันไม่ให้ไปปนกับแถวของตารางใน Word ที่เลขแถวซ้ำกัน
            "SELECT text FROM chunks WHERE path=? AND kind=? AND row BETWEEN ? AND ? ORDER BY id",
            (r["path"], r["kind"], r["row"] - span, r["row"] + span)).fetchall()
        return "\n".join(x[0] for x in rows) or r["text"]

    def context_lines(self, r, span=1):
        """บรรทัด/ย่อหน้าก่อนและหลังชิ้นที่ค้นเจอ (ชุดเดียวกับที่ส่งให้ AI อ่าน) → แสดงในการ์ดอ้างอิง"""
        if r["kind"] not in ("line", "para", "page") or not r.get("id"):
            return [], []
        if r["kind"] == "page":
            rows = self.db.execute(
                "SELECT id, text FROM chunks WHERE path=? AND row=? AND id BETWEEN ? AND ? ORDER BY id",
                (r["path"], r["row"], r["id"] - span, r["id"] + span)).fetchall()
        else:
            rows = self.db.execute(
                "SELECT id, text FROM chunks WHERE path=? AND kind=? AND row BETWEEN ? AND ? ORDER BY id",
                (r["path"], r["kind"], r["row"] - span, r["row"] + span)).fetchall()
        return [t for i, t in rows if i < r["id"]], [t for i, t in rows if i > r["id"]]

    @staticmethod
    def source(r):
        sh = r["sheet"]
        where = (f"{sh} › " if sh.startswith("ตาราง") else f"ชีท {sh} › ") if sh else ""
        unit = {"row": "แถว", "para": "ย่อหน้า", "page": "หน้า"}.get(r["kind"], "บรรทัด")
        return f"{r['path']} › {where}{unit} {r['row']}"
