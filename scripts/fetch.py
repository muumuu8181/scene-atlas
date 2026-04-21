"""
T05 + T08: DMM Webサービス 取得 & 正規化 & SQLite upsert

Usage:
  python fetch.py --source new
  python fetch.py --source ranking
  python fetch.py --source sale
  python fetch.py --source performer --keyword "出演者名"
  python fetch.py --source maker     --keyword "メーカー名"
  python fetch.py --source series    --keyword "シリーズ名"
  python fetch.py --source genre     --keyword "ジャンル名"

Environment variables (required):
  DMM_API_ID        — DMM Webサービス API ID
  DMM_AFFILIATE_ID  — DMMアフィリエイト ID

Environment variables (optional):
  DB_PATH  — SQLiteファイルのパス (default: ../db/fanza.db)
"""

import argparse
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# ------------------------------------------------------------------ paths ---

SCRIPT_DIR = Path(__file__).parent
DB_DEFAULT = SCRIPT_DIR.parent / "db" / "fanza.db"
RAW_DIR    = SCRIPT_DIR.parent / "db" / "raw"
SCHEMA     = SCRIPT_DIR.parent / "schema" / "schema.sql"

# ----------------------------------------------------------------- config ---

DMM_API_BASE = "https://api.dmm.com/affiliate/v3/ItemList"
SITE         = "FANZA"
SERVICE      = "digital"
FLOOR        = "videoa"   # 実写動画。FANZA TVは対象外
HITS_PER_REQ = 100        # API上限
RATE_SLEEP   = 1.5        # リクエスト間インターバル (秒)

# ----------------------------------------------------------------- helpers ---

def slugify(text: str) -> str:
    """タイトルや名前からURL用スラッグを生成する。"""
    text = unicodedata.normalize("NFKC", text)
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text).strip("-")
    return text or "unknown"


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def ensure_unique_slug(conn: sqlite3.Connection, table: str, slug: str) -> str:
    """スラッグが重複する場合に -2, -3 ... を付けて一意にする。"""
    base = slug
    i = 2
    while True:
        row = conn.execute(f"SELECT 1 FROM {table} WHERE slug = ?", (slug,)).fetchone()
        if row is None:
            return slug
        slug = f"{base}-{i}"
        i += 1

# ------------------------------------------------------------------ DB init ---

def open_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    # スキーマ適用 (初回のみテーブル作成)
    schema_sql = SCHEMA.read_text(encoding="utf-8")
    conn.executescript(schema_sql)
    conn.commit()
    return conn


# ----------------------------------------------------------------- API call ---

def call_dmm_api(api_id: str, affiliate_id: str, params: dict) -> dict:
    """DMM Webサービス APIを呼び出してJSONを返す。"""
    base_params = {
        "api_id":       api_id,
        "affiliate_id": affiliate_id,
        "site":         SITE,
        "service":      SERVICE,
        "floor":        FLOOR,
        "hits":         HITS_PER_REQ,
        "output":       "json",
    }
    base_params.update(params)
    url = DMM_API_BASE + "?" + urllib.parse.urlencode(base_params)

    req = urllib.request.Request(url, headers={"User-Agent": "fanza-realvideo-prototype/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.reason}") from e


def fetch_all(api_id: str, affiliate_id: str, extra_params: dict) -> list[dict]:
    """ページネーションを処理してフラットなアイテムリストを返す。"""
    items = []
    offset = 1
    while True:
        params = {"offset": offset, **extra_params}
        data = call_dmm_api(api_id, affiliate_id, params)
        result = data.get("result", {})
        batch = result.get("items", {}).get("item", [])
        if not batch:
            break
        items.extend(batch)
        total = int(result.get("result_count", 0))
        if offset + HITS_PER_REQ > total:
            break
        offset += HITS_PER_REQ
        time.sleep(RATE_SLEEP)
    return items


# --------------------------------------------------------------- normalize ---

def extract_int_price(price_str) -> int | None:
    """'¥1,980' や 1980 などから整数価格を取り出す。"""
    if price_str is None:
        return None
    s = str(price_str).replace(",", "").replace("¥", "").replace("円", "").strip()
    return int(s) if s.isdigit() else None


def normalize_item(raw: dict) -> dict:
    """DMM APIレスポンスの1件を内部スキーマ形式へ変換する。

    対応するスキーマ: docs/data_model_schema_2026-04-15.md
    """
    content_id = raw.get("content_id", "")
    product_id = raw.get("product_id", "")
    title      = (raw.get("title") or "").strip()

    # --- prices ---
    prices     = raw.get("prices", {}) or {}
    price_list = raw.get("list_price") or prices.get("list_price")
    price_now  = raw.get("price")      or prices.get("price")

    # --- dates ---
    release_date = None
    date_str = raw.get("date") or raw.get("release_date")
    if date_str:
        # APIは "2026-04-12 00:00:00" 形式
        release_date = date_str[:10]

    # --- images ---
    image_url  = raw.get("imageURL", {}) or {}
    main_img   = image_url.get("small") or image_url.get("list") or image_url.get("large")
    large_img  = image_url.get("large") or image_url.get("small")

    # --- URLs ---
    product_url   = raw.get("URL", "")
    affiliate_url = raw.get("affiliateURL", "")

    # --- maker ---
    maker_raw  = (raw.get("iteminfo", {}) or {}).get("maker", [{}]) or [{}]
    maker_name = maker_raw[0].get("name", "") if maker_raw else ""
    maker_id   = str(maker_raw[0].get("id", "")) if maker_raw else ""

    # --- series ---
    series_raw  = (raw.get("iteminfo", {}) or {}).get("series", [{}]) or [{}]
    series_name = series_raw[0].get("name", "") if series_raw else ""

    # --- performers ---
    actor_raw   = (raw.get("iteminfo", {}) or {}).get("actress", []) or []
    performers  = [{"name": a.get("name", ""), "dmm_id": str(a.get("id", ""))} for a in actor_raw]

    # --- genres ---
    genre_raw = (raw.get("iteminfo", {}) or {}).get("genre", []) or []
    genres    = [{"name": g.get("name", ""), "dmm_id": str(g.get("id", ""))} for g in genre_raw]

    # --- runtime ---
    vol = raw.get("volume")  # 分数の場合が多い
    runtime_minutes = int(vol) if vol and str(vol).isdigit() else None

    # --- floor / service filter ---
    floor   = raw.get("floor", FLOOR)
    service = "fanza_video" if floor == "videoa" else f"fanza_{floor}"

    return {
        "content_id":     content_id,
        "product_id":     product_id,
        "title":          title,
        "slug":           slugify(title) if title else slugify(content_id),
        "floor":          floor,
        "service":        service,
        "maker_name":     maker_name,
        "maker_dmm_id":   maker_id,
        "series_name":    series_name,
        "release_date":   release_date,
        "runtime_minutes": runtime_minutes,
        "price_current":  extract_int_price(price_now),
        "price_list":     extract_int_price(price_list),
        "product_url":    product_url,
        "affiliate_url":  affiliate_url,
        "main_image_url": main_img,
        "large_image_url": large_img,
        "performers":     performers,
        "genres":         genres,
        "_raw":           raw,
    }


# ------------------------------------------------------------------- upsert ---

def upsert_maker(conn: sqlite3.Connection, name: str) -> str | None:
    if not name:
        return None
    row = conn.execute("SELECT id FROM makers WHERE name = ?", (name,)).fetchone()
    if row:
        return row["id"]
    slug = ensure_unique_slug(conn, "makers", slugify(name))
    maker_id = conn.execute(
        "INSERT INTO makers (name, slug) VALUES (?, ?) RETURNING id",
        (name, slug),
    ).fetchone()["id"]
    conn.commit()
    return maker_id


def upsert_series(conn: sqlite3.Connection, name: str, maker_id: str | None) -> str | None:
    if not name:
        return None
    row = conn.execute("SELECT id FROM series WHERE name = ?", (name,)).fetchone()
    if row:
        return row["id"]
    slug = ensure_unique_slug(conn, "series", slugify(name))
    series_id = conn.execute(
        "INSERT INTO series (maker_id, name, slug) VALUES (?, ?, ?) RETURNING id",
        (maker_id, name, slug),
    ).fetchone()["id"]
    conn.commit()
    return series_id


def upsert_performer(conn: sqlite3.Connection, name: str) -> str | None:
    if not name:
        return None
    row = conn.execute("SELECT id FROM performers WHERE name = ?", (name,)).fetchone()
    if row:
        return row["id"]
    slug = ensure_unique_slug(conn, "performers", slugify(name))
    pid = conn.execute(
        "INSERT INTO performers (name, slug) VALUES (?, ?) RETURNING id",
        (name, slug),
    ).fetchone()["id"]
    conn.commit()
    return pid


def upsert_genre(conn: sqlite3.Connection, name: str) -> str | None:
    if not name:
        return None
    row = conn.execute("SELECT id FROM genres WHERE name = ?", (name,)).fetchone()
    if row:
        return row["id"]
    slug = ensure_unique_slug(conn, "genres", slugify(name))
    gid = conn.execute(
        "INSERT INTO genres (name, slug) VALUES (?, ?) RETURNING id",
        (name, slug),
    ).fetchone()["id"]
    conn.commit()
    return gid


def upsert_work(conn: sqlite3.Connection, item: dict) -> tuple[str, bool]:
    """worksテーブルへupsert。(id, is_new) を返す。"""
    existing = conn.execute(
        "SELECT id FROM works WHERE content_id = ?", (item["content_id"],)
    ).fetchone()

    maker_id   = upsert_maker(conn, item["maker_name"])
    series_id  = upsert_series(conn, item["series_name"], maker_id)
    slug       = item["slug"]
    now        = now_iso()

    if existing:
        work_id = existing["id"]
        conn.execute(
            """UPDATE works SET
               title=?, floor=?, service=?, maker_id=?, series_id=?,
               release_date=?, runtime_minutes=?, price_current=?, price_list=?,
               product_url=?, affiliate_url=?, main_image_url=?, large_image_url=?,
               raw_source_updated_at=?, updated_at=?
             WHERE id=?""",
            (
                item["title"], item["floor"], item["service"], maker_id, series_id,
                item["release_date"], item["runtime_minutes"],
                item["price_current"], item["price_list"],
                item["product_url"], item["affiliate_url"],
                item["main_image_url"], item["large_image_url"],
                now, now, work_id,
            ),
        )
        is_new = False
    else:
        slug = ensure_unique_slug(conn, "works", slug)
        row = conn.execute(
            """INSERT INTO works (
               content_id, product_id, title, slug, floor, service,
               maker_id, series_id, release_date, runtime_minutes,
               price_current, price_list, product_url, affiliate_url,
               main_image_url, large_image_url, raw_source_updated_at
             ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) RETURNING id""",
            (
                item["content_id"], item["product_id"], item["title"], slug,
                item["floor"], item["service"], maker_id, series_id,
                item["release_date"], item["runtime_minutes"],
                item["price_current"], item["price_list"],
                item["product_url"], item["affiliate_url"],
                item["main_image_url"], item["large_image_url"],
                now,
            ),
        ).fetchone()
        work_id = row["id"]
        is_new = True

    # performers
    conn.execute("DELETE FROM work_performers WHERE work_id = ?", (work_id,))
    for i, p in enumerate(item["performers"]):
        pid = upsert_performer(conn, p["name"])
        if pid:
            conn.execute(
                "INSERT OR IGNORE INTO work_performers (work_id, performer_id, sort_order) VALUES (?,?,?)",
                (work_id, pid, i),
            )

    # genres
    conn.execute("DELETE FROM work_genres WHERE work_id = ?", (work_id,))
    for g in item["genres"]:
        gid = upsert_genre(conn, g["name"])
        if gid:
            conn.execute(
                "INSERT OR IGNORE INTO work_genres (work_id, genre_id) VALUES (?,?)",
                (work_id, gid),
            )

    # manual review queue: 動画埋め込み未登録
    queue_exists = conn.execute(
        "SELECT 1 FROM manual_review_queue WHERE work_id=? AND review_type='sample_movie' AND status='open'",
        (work_id,),
    ).fetchone()
    if not queue_exists and is_new:
        conn.execute(
            "INSERT INTO manual_review_queue (work_id, review_type, priority, reason) VALUES (?,?,?,?)",
            (work_id, "sample_movie", "medium", "新規取込: 無料動画埋め込みコード未登録"),
        )
        conn.execute(
            "INSERT INTO manual_review_queue (work_id, review_type, priority, reason) VALUES (?,?,?,?)",
            (work_id, "affiliate", "high", "新規取込: 公式ツールでのアフィリエイト可否未確認"),
        )

    conn.commit()
    return work_id, is_new


# ------------------------------------------------------------- source params ---

SOURCE_PARAMS = {
    "new":      {"sort": "date"},
    "ranking":  {"sort": "rank"},
    "sale":     {"sort": "rank", "mono_stock": "monozukuri"},
}

KEYWORD_SOURCES = {"performer", "maker", "series", "genre"}

def build_extra_params(source: str, keyword: str | None) -> dict:
    if source in SOURCE_PARAMS:
        return SOURCE_PARAMS[source]
    if source in KEYWORD_SOURCES and keyword:
        return {"keyword": keyword, "sort": "date"}
    return {}


# ----------------------------------------------------------------------- main ---

def main():
    parser = argparse.ArgumentParser(description="Fetch FANZA video items and upsert to SQLite.")
    parser.add_argument("--source", required=True,
                        choices=["new", "ranking", "sale", "performer", "maker", "series", "genre"])
    parser.add_argument("--keyword", default=None,
                        help="performer / maker / series / genre で絞り込む場合のキーワード")
    parser.add_argument("--db", default=str(DB_DEFAULT))
    parser.add_argument("--dry-run", action="store_true", help="DBへ書き込まず結果をstdoutへ出力")
    args = parser.parse_args()

    api_id       = os.environ.get("DMM_API_ID")
    affiliate_id = os.environ.get("DMM_AFFILIATE_ID")

    if not api_id or not affiliate_id:
        print("ERROR: 環境変数 DMM_API_ID と DMM_AFFILIATE_ID を設定してください。", file=sys.stderr)
        sys.exit(1)

    extra_params = build_extra_params(args.source, args.keyword)
    db_path      = Path(args.db)

    print(f"[fetch] source={args.source} params={extra_params}")

    # --- 取得 ---
    raw_items = fetch_all(api_id, affiliate_id, extra_params)
    print(f"[fetch] {len(raw_items)} items fetched")

    # --- raw保存 ---
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    raw_path = RAW_DIR / f"{args.source}_{ts}.json"
    raw_path.write_text(json.dumps(raw_items, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[fetch] raw saved → {raw_path}")

    # --- 正規化 ---
    normalized = [normalize_item(r) for r in raw_items]

    # FANZA動画のみ (T10 フィルタ)
    normalized = [n for n in normalized if n["service"] == "fanza_video"]
    print(f"[fetch] {len(normalized)} items after fanza_video filter")

    if args.dry_run:
        print(json.dumps(normalized[:3], ensure_ascii=False, indent=2, default=str))
        return

    # --- upsert ---
    conn = open_db(db_path)

    run_id = conn.execute(
        "INSERT INTO import_runs (source_type) VALUES (?) RETURNING id", (args.source,)
    ).fetchone()["id"]
    conn.commit()

    upserted = 0
    try:
        for item in normalized:
            upsert_work(conn, item)
            upserted += 1

        conn.execute(
            "UPDATE import_runs SET status='succeeded', finished_at=?, fetched_count=?, upserted_count=? WHERE id=?",
            (now_iso(), len(raw_items), upserted, run_id),
        )
        conn.commit()
        print(f"[fetch] done: {upserted} upserted → {db_path}")

    except Exception as exc:
        conn.execute(
            "UPDATE import_runs SET status='failed', finished_at=?, error_message=? WHERE id=?",
            (now_iso(), str(exc), run_id),
        )
        conn.commit()
        raise


if __name__ == "__main__":
    main()
