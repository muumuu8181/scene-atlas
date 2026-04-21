"""
T24 + T25: 静的ページ生成スクリプト

DBから作品データを読み、output/ 以下に静的HTMLを生成する。

Usage:
  python generate.py               # 全種生成
  python generate.py --type works  # 作品詳細のみ
  python generate.py --type list   # 一覧ページのみ

依存:
  pip install jinja2

Environment variables (optional):
  DB_PATH  — SQLiteファイルのパス (default: ../db/fanza.db)
  OUT_DIR  — 出力先ルートディレクトリ (default: ../output)
"""

import argparse
import os
import sqlite3
from pathlib import Path

try:
    from jinja2 import Environment, FileSystemLoader, select_autoescape
except ImportError:
    print("ERROR: pip install jinja2 を先に実行してください。")
    raise

SCRIPT_DIR   = Path(__file__).parent
DB_DEFAULT   = SCRIPT_DIR.parent / "db" / "fanza.db"
TMPL_DIR     = SCRIPT_DIR.parent / "templates"
OUT_DEFAULT  = SCRIPT_DIR.parent / "output"

WORKS_PER_PAGE = 24


# ------------------------------------------------------------------ DB helpers ---

def open_db(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def fmt_price(val) -> str:
    if val is None:
        return ""
    return f"{int(val):,}"


def discount_pct(price_current, price_list) -> int | None:
    if price_current and price_list and price_list > price_current:
        return round((price_list - price_current) / price_list * 100)
    return None


def get_work_full(conn: sqlite3.Connection, work_id: str) -> dict | None:
    row = conn.execute("""
        SELECT w.*, m.name AS maker_name, m.slug AS maker_slug,
               s.name AS series_name, s.slug AS series_slug
        FROM works w
        LEFT JOIN makers m ON m.id = w.maker_id
        LEFT JOIN series s ON s.id = w.series_id
        WHERE w.id = ?
    """, (work_id,)).fetchone()
    if not row:
        return None

    performers = conn.execute("""
        SELECT p.name, p.slug FROM performers p
        JOIN work_performers wp ON wp.performer_id = p.id
        WHERE wp.work_id = ? ORDER BY wp.sort_order
    """, (work_id,)).fetchall()

    genres = conn.execute("""
        SELECT g.name FROM genres g
        JOIN work_genres wg ON wg.genre_id = g.id
        WHERE wg.work_id = ?
    """, (work_id,)).fetchall()

    d = dict(row)
    d["performers"]      = [p["name"] for p in performers]
    d["performer_slugs"] = [p["slug"] for p in performers]
    d["genres"]          = [g["name"] for g in genres]
    d["maker"]           = d.pop("maker_name", "")
    d["maker_slug"]      = d.pop("maker_slug", "")
    d["series"]          = d.pop("series_name", "")
    d["series_slug"]     = d.pop("series_slug", "")
    d["price_current_fmt"] = fmt_price(d.get("price_current"))
    d["price_list_fmt"]    = fmt_price(d.get("price_list"))
    d["discount_pct"]      = discount_pct(d.get("price_current"), d.get("price_list"))
    return d


def get_related_works(conn: sqlite3.Connection, work: dict, limit: int = 6) -> list[dict]:
    """同一メーカーまたは出演者から関連作品を取得。対象外・未公開は除く。"""
    rows = conn.execute("""
        SELECT w.id, w.slug, w.title, w.main_image_url, w.price_current,
               m.name AS maker_name
        FROM works w
        LEFT JOIN makers m ON m.id = w.maker_id
        WHERE w.id != ?
          AND w.publish_status = 'published'
          AND w.affiliate_status = 'confirmed'
          AND (w.maker_id = (SELECT maker_id FROM works WHERE id=?)
               OR w.id IN (
                 SELECT DISTINCT wp2.work_id FROM work_performers wp2
                 WHERE wp2.performer_id IN (
                   SELECT performer_id FROM work_performers WHERE work_id=?
                 )
               ))
        ORDER BY w.release_date DESC
        LIMIT ?
    """, (work["id"], work["id"], work["id"], limit)).fetchall()

    result = []
    for r in rows:
        d = dict(r)
        d["maker"] = d.pop("maker_name", "")
        d["price_current_fmt"] = fmt_price(d.get("price_current"))
        result.append(d)
    return result


def get_publishable_works(conn: sqlite3.Connection) -> list[dict]:
    """公開可能な作品一覧 (automation_boundary §公開判定ロジック に準拠)。"""
    rows = conn.execute("""
        SELECT w.id, w.slug, w.title, w.main_image_url, w.price_current, w.price_list,
               w.release_date, w.affiliate_url, w.affiliate_status,
               m.name AS maker_name, m.slug AS maker_slug,
               s.name AS series_name
        FROM works w
        LEFT JOIN makers m ON m.id = w.maker_id
        LEFT JOIN series s ON s.id = w.series_id
        WHERE w.service = 'fanza_video'
          AND w.affiliate_status = 'confirmed'
          AND w.publish_status = 'published'
          AND w.main_image_url IS NOT NULL
        ORDER BY w.release_date DESC
    """).fetchall()

    result = []
    for r in rows:
        d = dict(r)
        performers = conn.execute("""
            SELECT p.name, p.slug FROM performers p
            JOIN work_performers wp ON wp.performer_id = p.id
            WHERE wp.work_id = ? ORDER BY wp.sort_order LIMIT 3
        """, (r["id"],)).fetchall()
        genres = conn.execute("""
            SELECT g.name FROM genres g
            JOIN work_genres wg ON wg.genre_id = g.id
            WHERE wg.work_id = ? LIMIT 4
        """, (r["id"],)).fetchall()

        d["performers"] = [p["name"] for p in performers]
        d["maker"]      = d.pop("maker_name", "")
        d["genres"]     = [g["name"] for g in genres]
        d["price_current_fmt"] = fmt_price(d.get("price_current"))
        d["price_list_fmt"]    = fmt_price(d.get("price_list"))
        d["badge"]      = None
        result.append(d)
    return result


# ---------------------------------------------------------------- breadcrumb ---

def breadcrumb(*items) -> str:
    """[(label, url), ...] のリストからHTMLを生成。最後は <span>。"""
    parts = []
    for i, (label, url) in enumerate(items):
        if i < len(items) - 1:
            parts.append(f'<a href="{url}">{label}</a>')
            parts.append('<span aria-hidden="true">›</span>')
        else:
            parts.append(f'<span>{label}</span>')
    return " ".join(parts)


# ---------------------------------------------------------------- write html ---

def write_html(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


# --------------------------------------------------------------- generators ---

def generate_detail_pages(conn, env, out_dir: Path):
    """T25: 全公開作品の詳細ページを生成。"""
    tmpl = env.get_template("detail.html")
    work_ids = [r["id"] for r in conn.execute(
        "SELECT id FROM works WHERE publish_status='published' AND affiliate_status='confirmed'"
    ).fetchall()]

    count = 0
    for work_id in work_ids:
        work = get_work_full(conn, work_id)
        if not work:
            continue
        related = get_related_works(conn, work)

        crumb_html = breadcrumb(
            ("トップ", "/"),
            ("作品一覧", "/works/"),
            (work["title"], f"/works/{work['slug']}/"),
        )

        # publish_statusがpublishedでもaffiliate未確認ならnoindex
        noindex = "" if work["affiliate_status"] == "confirmed" else '<meta name="robots" content="noindex">'

        html = tmpl.render(
            work=work,
            related_works=related,
            breadcrumb_html=crumb_html,
            noindex_tag=noindex,
            meta_description=f"{work['title']} — {work['maker']} / {', '.join(work['performers'][:2])} の作品詳細ページ",
        )
        write_html(out_dir / "works" / work["slug"] / "index.html", html)
        count += 1

    print(f"[generate] detail: {count} pages → {out_dir}/works/")


def generate_list_pages(conn, env, out_dir: Path):
    """T24: 出演者 / メーカー / シリーズ / ランキング / 新着 の一覧ページを生成。"""
    works = get_publishable_works(conn)

    def paginate_and_write(items, base_path: Path, kicker: str, title: str, desc: str,
                           crumb_items: list, related_links: list = None):
        pages = [items[i:i+WORKS_PER_PAGE] for i in range(0, len(items), WORKS_PER_PAGE)] or [[]]
        for page_num, page_items in enumerate(pages, 1):
            crumb = breadcrumb(*crumb_items)
            if page_num > 1:
                page_path = base_path / f"page/{page_num}"
                crumb += f' › <span>p.{page_num}</span>'
            else:
                page_path = base_path

            # pagination HTML
            total_pages = len(pages)
            pag_parts = []
            for p in range(1, total_pages + 1):
                href = str(base_path / f"page/{p}").replace("\\", "/") if p > 1 else str(base_path).replace("\\", "/")
                if p == page_num:
                    pag_parts.append(f'<span class="current">{p}</span>')
                else:
                    pag_parts.append(f'<a href="/{href.lstrip("/")}/">{p}</a>')
            pagination_html = f'<div class="pagination">{"".join(pag_parts)}</div>' if total_pages > 1 else ""

            tmpl = env.get_template("list.html")
            html = tmpl.render(
                works=page_items,
                page_title=title,
                page_kicker=kicker,
                page_description=desc,
                breadcrumb_html=crumb,
                noindex_tag="" if page_items else '<meta name="robots" content="noindex">',
                pagination_html=pagination_html,
                related_links=related_links or [],
            )
            out_path = out_dir / page_path / "index.html"
            write_html(out_path, html)

    # -- 新着 (全作品を発売日降順) ---
    paginate_and_write(
        works,
        Path("works"),
        "New Arrivals",
        "新着作品",
        "FANZAの新着実写動画をまとめて紹介。出演者・メーカー・シリーズから深掘りできます。",
        [("トップ", "/"), ("新着作品", "/works/")],
    )

    # -- 出演者別 ---
    performers_rows = conn.execute(
        "SELECT id, name, slug FROM performers WHERE status='active' ORDER BY name"
    ).fetchall()
    for p in performers_rows:
        p_works = [w for w in works if p["name"] in w["performers"]]
        if not p_works:
            continue
        paginate_and_write(
            p_works,
            Path("performers") / p["slug"],
            "Performer",
            f'{p["name"]} の出演作品',
            f'{p["name"]} が出演するFANZA実写動画の一覧。代表作から探せます。',
            [("トップ", "/"), ("出演者", "/performers/"), (p["name"], f"/performers/{p['slug']}/")],
        )

    # -- メーカー別 ---
    makers_rows = conn.execute(
        "SELECT id, name, slug FROM makers WHERE status='active' ORDER BY name"
    ).fetchall()
    for m in makers_rows:
        m_works = [w for w in works if w.get("maker") == m["name"]]
        if not m_works:
            continue
        paginate_and_write(
            m_works,
            Path("makers") / m["slug"],
            "Maker",
            f'{m["name"]} の作品一覧',
            f'{m["name"]} が制作するFANZA実写動画の一覧。シリーズや出演者で絞り込めます。',
            [("トップ", "/"), ("メーカー", "/makers/"), (m["name"], f"/makers/{m['slug']}/")],
        )

    # -- シリーズ別 ---
    series_rows = conn.execute(
        "SELECT s.id, s.name, s.slug FROM series s WHERE s.status='active' ORDER BY s.name"
    ).fetchall()
    for s in series_rows:
        s_works = [w for w in works if w.get("series_name") == s["name"]]
        if not s_works:
            continue
        paginate_and_write(
            s_works,
            Path("series") / s["slug"],
            "Series",
            f'{s["name"]} シリーズ作品',
            f'{s["name"]} の全作品一覧。',
            [("トップ", "/"), ("シリーズ", "/series/"), (s["name"], f"/series/{s['slug']}/")],
        )

    # -- ランキング (price_currentで降順 = 人気代替) ---
    # 本来はAPIのrankフィールドを使う。現状はrelease_date降順をランキング代替とする。
    rank_works = works[:50]
    paginate_and_write(
        rank_works,
        Path("ranking"),
        "Ranking",
        "週間ランキング",
        "FANZAの実写動画 注目作品ランキング。",
        [("トップ", "/"), ("ランキング", "/ranking/")],
    )

    print(f"[generate] list pages done → {out_dir}/")


# ----------------------------------------------------------------------- main ---

def main():
    parser = argparse.ArgumentParser(description="Generate static HTML from FANZA SQLite DB.")
    parser.add_argument("--type", choices=["works", "list", "all"], default="all")
    parser.add_argument("--db", default=str(DB_DEFAULT))
    parser.add_argument("--out", default=str(OUT_DEFAULT))
    args = parser.parse_args()

    db_path  = Path(args.db)
    out_dir  = Path(args.out)

    if not db_path.exists():
        print(f"ERROR: DB が見つかりません: {db_path}")
        print("先に scripts/fetch.py を実行してデータを取り込んでください。")
        return

    env = Environment(
        loader=FileSystemLoader(str(TMPL_DIR)),
        autoescape=select_autoescape(["html"]),
    )

    conn = open_db(db_path)

    if args.type in ("list", "all"):
        generate_list_pages(conn, env, out_dir)
    if args.type in ("works", "all"):
        generate_detail_pages(conn, env, out_dir)

    print(f"[generate] complete → {out_dir}")


if __name__ == "__main__":
    main()
