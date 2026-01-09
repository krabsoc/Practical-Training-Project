import os
import sqlite3
from datetime import datetime


def _now():
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")


def ensure_data_dir(db_path):
    data_dir = os.path.dirname(db_path)
    if data_dir and not os.path.exists(data_dir):
        os.makedirs(data_dir, exist_ok=True)


def get_connection(db_path):
    ensure_data_dir(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS crawler_sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            code TEXT NOT NULL UNIQUE,
            base_url TEXT NOT NULL,
            crawler_type TEXT,
            identifier TEXT,
            script_path TEXT,
            remark TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        )
        """
    )
    _ensure_source_columns(cur)
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS crawl_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_code TEXT NOT NULL,
            query TEXT NOT NULL,
            status TEXT NOT NULL,
            result_count INTEGER NOT NULL DEFAULT 0,
            message TEXT,
            created_at TEXT NOT NULL,
            last_run_at TEXT
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS crawl_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            summary TEXT,
            query TEXT,
            source_code TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(job_id) REFERENCES crawl_jobs(id)
        )
        """
    )
    _ensure_result_columns(cur)
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS collect_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT NOT NULL,
            source_code TEXT NOT NULL,
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            summary TEXT,
            image_url TEXT,
            collected_at TEXT NOT NULL,
            UNIQUE(url, query, source_code)
        )
        """
    )
    _ensure_collect_columns(cur)
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS deep_collects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            collect_item_id INTEGER NOT NULL UNIQUE,
            url TEXT NOT NULL,
            title TEXT,
            raw_content TEXT,
            ai_content TEXT,
            status TEXT NOT NULL,
            message TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(collect_item_id) REFERENCES collect_items(id)
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS ai_models (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            api_url TEXT NOT NULL,
            api_key TEXT NOT NULL,
            model_name TEXT NOT NULL,
            system_prompt TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    _ensure_ai_model_columns(cur)
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS ai_token_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            model_id INTEGER NOT NULL,
            prompt_tokens INTEGER NOT NULL DEFAULT 0,
            completion_tokens INTEGER NOT NULL DEFAULT 0,
            total_tokens INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(model_id) REFERENCES ai_models(id)
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS ai_chat_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            is_saved INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS ai_chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(session_id) REFERENCES ai_chat_sessions(id)
        )
        """
    )
    conn.commit()
    conn.close()


def _ensure_source_columns(cur):
    cur.execute("PRAGMA table_info(crawler_sources)")
    columns = {row["name"] for row in cur.fetchall()}
    if "crawler_type" not in columns:
        cur.execute("ALTER TABLE crawler_sources ADD COLUMN crawler_type TEXT")
    if "identifier" not in columns:
        cur.execute("ALTER TABLE crawler_sources ADD COLUMN identifier TEXT")
    if "script_path" not in columns:
        cur.execute("ALTER TABLE crawler_sources ADD COLUMN script_path TEXT")
    if "remark" not in columns:
        cur.execute("ALTER TABLE crawler_sources ADD COLUMN remark TEXT")


def _ensure_result_columns(cur):
    cur.execute("PRAGMA table_info(crawl_results)")
    columns = {row["name"] for row in cur.fetchall()}
    if "query" not in columns:
        cur.execute("ALTER TABLE crawl_results ADD COLUMN query TEXT")
    if "source_code" not in columns:
        cur.execute("ALTER TABLE crawl_results ADD COLUMN source_code TEXT")


def _ensure_collect_columns(cur):
    cur.execute("PRAGMA table_info(collect_items)")
    columns = {row["name"] for row in cur.fetchall()}
    if "query" not in columns:
        cur.execute("ALTER TABLE collect_items ADD COLUMN query TEXT")
    if "source_code" not in columns:
        cur.execute("ALTER TABLE collect_items ADD COLUMN source_code TEXT")
    if "title" not in columns:
        cur.execute("ALTER TABLE collect_items ADD COLUMN title TEXT")
    if "url" not in columns:
        cur.execute("ALTER TABLE collect_items ADD COLUMN url TEXT")
    if "summary" not in columns:
        cur.execute("ALTER TABLE collect_items ADD COLUMN summary TEXT")
    if "image_url" not in columns:
        cur.execute("ALTER TABLE collect_items ADD COLUMN image_url TEXT")
    if "collected_at" not in columns:
        cur.execute("ALTER TABLE collect_items ADD COLUMN collected_at TEXT")
    if "deep_status" not in columns:
        cur.execute("ALTER TABLE collect_items ADD COLUMN deep_status TEXT")
    if "deep_updated_at" not in columns:
        cur.execute("ALTER TABLE collect_items ADD COLUMN deep_updated_at TEXT")
    if "deep_collect_id" not in columns:
        cur.execute("ALTER TABLE collect_items ADD COLUMN deep_collect_id INTEGER")


def _ensure_ai_model_columns(cur):
    cur.execute("PRAGMA table_info(ai_models)")
    columns = {row["name"] for row in cur.fetchall()}
    if "updated_at" not in columns:
        cur.execute("ALTER TABLE ai_models ADD COLUMN updated_at TEXT")
        cur.execute(
            """
            UPDATE ai_models
            SET updated_at = COALESCE(updated_at, created_at)
            """
        )


def seed_sources(db_path):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM crawler_sources WHERE code = ?", ("baidu",))
    exists = cur.fetchone()
    if not exists:
        cur.execute(
            """
            INSERT INTO crawler_sources
            (name, code, base_url, crawler_type, identifier, script_path, remark, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "百度搜索",
                "baidu",
                "https://www.baidu.com/s",
                "通用爬虫",
                "baidu-search",
                "crawler_service.BaiduCrawler",
                "百度关键词搜索",
                1,
                _now(),
            ),
        )
        conn.commit()
    cur.execute("SELECT 1 FROM crawler_sources WHERE code = ?", ("baidu_news",))
    exists = cur.fetchone()
    if not exists:
        cur.execute(
            """
            INSERT INTO crawler_sources
            (name, code, base_url, crawler_type, identifier, script_path, remark, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "百度新闻",
                "baidu_news",
                "https://news.baidu.com/ns",
                "通用爬虫",
                "baidu-news",
                "crawler_service.BaiduCrawler",
                "百度新闻关键词检索",
                1,
                _now(),
            ),
        )
        conn.commit()
    cur.execute("SELECT 1 FROM crawler_sources WHERE code = ?", ("bing",))
    exists = cur.fetchone()
    if not exists:
        cur.execute(
            """
            INSERT INTO crawler_sources
            (name, code, base_url, crawler_type, identifier, script_path, remark, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "必应搜索",
                "bing",
                "https://www.bing.com/search",
                "通用爬虫",
                "bing-search",
                "crawler_service.BingCrawler",
                "必应关键词搜索",
                1,
                _now(),
            ),
        )
        conn.commit()
    conn.close()


def seed_ai_models(db_path):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM ai_models WHERE model_name = ?", ("Qwen/Qwen3-8B",))
    exists = cur.fetchone()
    if not exists:
        cur.execute(
            """
            INSERT INTO ai_models
            (name, api_url, api_key, model_name, system_prompt, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Qwen3 8B",
                "https://api.siliconflow.cn/v1/",
                "sk-tsgzbsilgtqehkswnrfmhltasgfascwlxiupulreawyzzppy",
                "Qwen/Qwen3-8B",
                "你是政企舆情分析助手，请用简洁专业的中文回答。",
                1,
                _now(),
                _now(),
            ),
        )
        conn.commit()
    conn.close()


def list_sources(db_path):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, name, code, base_url, crawler_type, identifier, script_path, remark,
               is_active, created_at
        FROM crawler_sources
        ORDER BY id DESC
        """
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def add_source(db_path, name, code, base_url, crawler_type="", identifier="", script_path="", remark=""):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO crawler_sources
        (name, code, base_url, crawler_type, identifier, script_path, remark, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (name, code, base_url, crawler_type, identifier, script_path, remark, 1, _now()),
    )
    conn.commit()
    conn.close()


def create_job(db_path, source_code, query):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO crawl_jobs (source_code, query, status, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (source_code, query, "running", _now()),
    )
    job_id = cur.lastrowid
    conn.commit()
    conn.close()
    return job_id


def finish_job(db_path, job_id, status, result_count, message=""):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE crawl_jobs
        SET status = ?, result_count = ?, message = ?, last_run_at = ?
        WHERE id = ?
        """,
        (status, result_count, message, _now(), job_id),
    )
    conn.commit()
    conn.close()


def save_results(db_path, job_id, results, query=None, source_code=None):
    conn = get_connection(db_path)
    cur = conn.cursor()
    for item in results:
        cur.execute(
            """
            INSERT INTO crawl_results (job_id, title, url, summary, query, source_code, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_id,
                item["title"],
                item["url"],
                item.get("summary", ""),
                query or item.get("query", ""),
                source_code or item.get("source_code", ""),
                _now(),
            ),
        )
    conn.commit()
    conn.close()


def list_jobs(db_path, limit=10):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, source_code, query, status, result_count, message, created_at, last_run_at
        FROM crawl_jobs
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def get_job(db_path, job_id):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, source_code, query, status, result_count, message, created_at, last_run_at
        FROM crawl_jobs
        WHERE id = ?
        """,
        (job_id,),
    )
    row = cur.fetchone()
    conn.close()
    return row


def list_results_by_job(db_path, job_id, limit=20):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT title, url, summary, query, source_code, created_at
        FROM crawl_results
        WHERE job_id = ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (job_id, limit),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def save_collect_items(db_path, items):
    conn = get_connection(db_path)
    cur = conn.cursor()
    total = 0
    changes_before = conn.total_changes
    for item in items:
        total += 1
        cur.execute(
            """
            INSERT OR IGNORE INTO collect_items
            (query, source_code, title, url, summary, image_url, collected_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item.get("query", ""),
                item.get("source_code", ""),
                item.get("title", ""),
                item.get("url", ""),
                item.get("summary", ""),
                item.get("image_url", ""),
                _now(),
            ),
        )
    conn.commit()
    saved = conn.total_changes - changes_before
    duplicates = max(total - saved, 0)
    conn.close()
    return {"saved": saved, "duplicates": duplicates, "total": total}


def list_collect_items(db_path, keyword="", offset=0, limit=10):
    conn = get_connection(db_path)
    cur = conn.cursor()
    like = f"%{keyword}%"
    cur.execute(
        """
        SELECT id, query, source_code, title, url, summary, image_url, collected_at,
               deep_status, deep_updated_at, deep_collect_id
        FROM collect_items
        WHERE ? = '' OR title LIKE ? OR summary LIKE ? OR query LIKE ? OR url LIKE ?
        ORDER BY id DESC
        LIMIT ? OFFSET ?
        """,
        (keyword, like, like, like, like, limit, offset),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def count_collect_items(db_path, keyword=""):
    conn = get_connection(db_path)
    cur = conn.cursor()
    like = f"%{keyword}%"
    cur.execute(
        """
        SELECT COUNT(1) AS total
        FROM collect_items
        WHERE ? = '' OR title LIKE ? OR summary LIKE ? OR query LIKE ? OR url LIKE ?
        """,
        (keyword, like, like, like, like),
    )
    row = cur.fetchone()
    conn.close()
    return row["total"] if row else 0


def count_sources(db_path, active_only=True):
    conn = get_connection(db_path)
    cur = conn.cursor()
    if active_only:
        cur.execute("SELECT COUNT(1) AS total FROM crawler_sources WHERE is_active = 1")
    else:
        cur.execute("SELECT COUNT(1) AS total FROM crawler_sources")
    row = cur.fetchone()
    conn.close()
    return row["total"] if row else 0


def collect_trend(db_path, days=7):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT substr(collected_at, 1, 10) AS day, COUNT(1) AS total
        FROM collect_items
        WHERE collected_at >= datetime('now', ?)
        GROUP BY day
        ORDER BY day ASC
        """,
        (f"-{int(days)} days",),
    )
    rows = cur.fetchall()
    conn.close()
    return [{"day": row["day"], "total": row["total"]} for row in rows]


def source_distribution(db_path, limit=8):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT source_code, COUNT(1) AS total
        FROM collect_items
        GROUP BY source_code
        ORDER BY total DESC
        LIMIT ?
        """,
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [{"source_code": row["source_code"], "total": row["total"]} for row in rows]


def sum_token_usage_since(db_path, hours=24):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT COALESCE(SUM(total_tokens), 0) AS total
        FROM ai_token_usage
        WHERE created_at >= datetime('now', ?)
        """,
        (f"-{int(hours)} hours",),
    )
    row = cur.fetchone()
    conn.close()
    return row["total"] if row else 0


def collect_counts_summary(db_path):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT
            COALESCE(SUM(CASE WHEN collected_at >= date('now') THEN 1 ELSE 0 END), 0) AS today_total,
            COALESCE(SUM(CASE WHEN collected_at >= date('now', '-7 days') THEN 1 ELSE 0 END), 0) AS week_total,
            COALESCE(SUM(CASE WHEN collected_at >= date('now', '-30 days') THEN 1 ELSE 0 END), 0) AS month_total,
            COUNT(1) AS all_total
        FROM collect_items
        """
    )
    row = cur.fetchone()
    conn.close()
    if not row:
        return {"today": 0, "week": 0, "month": 0, "total": 0}
    return {
        "today": row["today_total"],
        "week": row["week_total"],
        "month": row["month_total"],
        "total": row["all_total"],
    }


def deep_collect_summary(db_path):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT
            COALESCE(SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END), 0) AS success_total,
            COALESCE(SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END), 0) AS failed_total,
            COUNT(1) AS total
        FROM deep_collects
        """
    )
    row = cur.fetchone()
    conn.close()
    if not row:
        return {"success": 0, "failed": 0, "total": 0}
    return {
        "success": row["success_total"],
        "failed": row["failed_total"],
        "total": row["total"],
    }


def top_queries(db_path, limit=8):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT query, COUNT(1) AS total
        FROM collect_items
        WHERE query IS NOT NULL AND query != ''
        GROUP BY query
        ORDER BY total DESC
        LIMIT ?
        """,
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [{"name": row["query"], "total": row["total"]} for row in rows]


def industry_radar(db_path):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT title, summary
        FROM collect_items
        ORDER BY id DESC
        LIMIT 300
        """
    )
    rows = cur.fetchall()
    conn.close()
    categories = {
        "政务机构": ["政府", "政务", "政策", "公告", "公示"],
        "教育高校": ["学校", "高校", "大学", "学院", "招生", "教育"],
        "科技互联网": ["科技", "互联网", "AI", "人工智能", "软件", "芯片"],
        "制造产业": ["制造", "产业", "工厂", "工程", "装备", "企业"],
        "医疗民生": ["医院", "医疗", "健康", "民生", "服务", "社区"],
    }
    scores = {key: 0 for key in categories}
    for row in rows:
        text = f"{row['title'] or ''} {row['summary'] or ''}".lower()
        for key, words in categories.items():
            for word in words:
                if word.lower() in text:
                    scores[key] += 1
                    break
    return [{"name": k, "value": v} for k, v in scores.items()]


def chat_summary(db_path):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(1) AS total FROM ai_chat_sessions")
    session_total = cur.fetchone()["total"]
    cur.execute("SELECT COUNT(1) AS total FROM ai_chat_messages")
    msg_total = cur.fetchone()["total"]
    conn.close()
    return {"sessions": session_total, "messages": msg_total}


def delete_collect_items(db_path, ids):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        f"DELETE FROM collect_items WHERE id IN ({','.join('?' for _ in ids)})", ids
    )
    conn.commit()
    conn.close()


def list_collect_items_by_ids(db_path, ids):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        f"""
        SELECT id, query, source_code, title, url, summary, image_url, collected_at,
               deep_status, deep_updated_at, deep_collect_id
        FROM collect_items
        WHERE id IN ({','.join('?' for _ in ids)})
        """,
        ids,
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def get_active_ai_model(db_path):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, name, api_url, api_key, model_name, system_prompt, is_active, created_at,
               updated_at
        FROM ai_models
        WHERE is_active = 1
        ORDER BY updated_at DESC, id DESC
        LIMIT 1
        """
    )
    row = cur.fetchone()
    conn.close()
    return row


def upsert_deep_collect(
    db_path,
    collect_item_id,
    url,
    title,
    raw_content,
    ai_content,
    status,
    message="",
):
    conn = get_connection(db_path)
    cur = conn.cursor()
    now = _now()
    cur.execute(
        """
        INSERT INTO deep_collects
        (collect_item_id, url, title, raw_content, ai_content, status, message, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(collect_item_id) DO UPDATE SET
            url = excluded.url,
            title = excluded.title,
            raw_content = excluded.raw_content,
            ai_content = excluded.ai_content,
            status = excluded.status,
            message = excluded.message,
            updated_at = excluded.updated_at
        """,
        (
            collect_item_id,
            url,
            title,
            raw_content,
            ai_content,
            status,
            message,
            now,
            now,
        ),
    )
    deep_id = cur.execute(
        "SELECT id FROM deep_collects WHERE collect_item_id = ?", (collect_item_id,)
    ).fetchone()
    deep_id = deep_id["id"] if deep_id else None
    cur.execute(
        """
        UPDATE collect_items
        SET deep_status = ?, deep_updated_at = ?, deep_collect_id = ?
        WHERE id = ?
        """,
        (status, now, deep_id, collect_item_id),
    )
    conn.commit()
    conn.close()
    return deep_id


def list_deep_collects(db_path, keyword="", offset=0, limit=10, item_id=None):
    conn = get_connection(db_path)
    cur = conn.cursor()
    like = f"%{keyword}%"
    if item_id:
        cur.execute(
            """
            SELECT id, collect_item_id, url, title, raw_content, ai_content, status, message,
                   created_at, updated_at
            FROM deep_collects
            WHERE collect_item_id = ?
            ORDER BY updated_at DESC
            LIMIT ? OFFSET ?
            """,
            (item_id, limit, offset),
        )
    else:
        cur.execute(
            """
            SELECT id, collect_item_id, url, title, raw_content, ai_content, status, message,
                   created_at, updated_at
            FROM deep_collects
            WHERE ? = '' OR title LIKE ? OR url LIKE ? OR raw_content LIKE ? OR ai_content LIKE ?
            ORDER BY updated_at DESC
            LIMIT ? OFFSET ?
            """,
            (keyword, like, like, like, like, limit, offset),
        )
    rows = cur.fetchall()
    conn.close()
    return rows


def count_deep_collects(db_path, keyword="", item_id=None):
    conn = get_connection(db_path)
    cur = conn.cursor()
    if item_id:
        cur.execute(
            """
            SELECT COUNT(1) AS total
            FROM deep_collects
            WHERE collect_item_id = ?
            """,
            (item_id,),
        )
    else:
        like = f"%{keyword}%"
        cur.execute(
            """
            SELECT COUNT(1) AS total
            FROM deep_collects
            WHERE ? = '' OR title LIKE ? OR url LIKE ? OR raw_content LIKE ? OR ai_content LIKE ?
            """,
            (keyword, like, like, like, like),
        )
    row = cur.fetchone()
    conn.close()
    return row["total"] if row else 0


def get_deep_collect(db_path, deep_id):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, collect_item_id, url, title, raw_content, ai_content, status, message,
               created_at, updated_at
        FROM deep_collects
        WHERE id = ?
        """,
        (deep_id,),
    )
    row = cur.fetchone()
    conn.close()
    return row


def update_deep_collect(db_path, deep_id, title, raw_content, ai_content, status, message=""):
    conn = get_connection(db_path)
    cur = conn.cursor()
    row = cur.execute(
        "SELECT collect_item_id FROM deep_collects WHERE id = ?", (deep_id,)
    ).fetchone()
    cur.execute(
        """
        UPDATE deep_collects
        SET title = ?, raw_content = ?, ai_content = ?, status = ?, message = ?, updated_at = ?
        WHERE id = ?
        """,
        (title, raw_content, ai_content, status, message, _now(), deep_id),
    )
    if row:
        cur.execute(
            """
            UPDATE collect_items
            SET deep_status = ?, deep_updated_at = ?
            WHERE id = ?
            """,
            (status, _now(), row["collect_item_id"]),
        )
    conn.commit()
    conn.close()


def delete_deep_collects(db_path, ids):
    conn = get_connection(db_path)
    cur = conn.cursor()
    rows = cur.execute(
        f"SELECT collect_item_id FROM deep_collects WHERE id IN ({','.join('?' for _ in ids)})",
        ids,
    ).fetchall()
    cur.execute(
        f"DELETE FROM deep_collects WHERE id IN ({','.join('?' for _ in ids)})", ids
    )
    for row in rows:
        cur.execute(
            """
            UPDATE collect_items
            SET deep_status = NULL, deep_updated_at = NULL, deep_collect_id = NULL
            WHERE id = ?
            """,
            (row["collect_item_id"],),
        )
    conn.commit()
    conn.close()


def create_chat_session(db_path, title):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO ai_chat_sessions (title, is_saved, created_at, updated_at)
        VALUES (?, ?, ?, ?)
        """,
        (title, 0, _now(), _now()),
    )
    session_id = cur.lastrowid
    conn.commit()
    conn.close()
    return session_id


def list_chat_sessions(db_path, limit=50):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, title, is_saved, created_at, updated_at
        FROM ai_chat_sessions
        ORDER BY updated_at DESC
        LIMIT ?
        """,
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def get_chat_session(db_path, session_id):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, title, is_saved, created_at, updated_at
        FROM ai_chat_sessions
        WHERE id = ?
        """,
        (session_id,),
    )
    row = cur.fetchone()
    conn.close()
    return row


def update_chat_session_title(db_path, session_id, title):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE ai_chat_sessions
        SET title = ?, updated_at = ?
        WHERE id = ?
        """,
        (title, _now(), session_id),
    )
    conn.commit()
    conn.close()


def save_chat_session(db_path, session_id):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE ai_chat_sessions
        SET is_saved = 1, updated_at = ?
        WHERE id = ?
        """,
        (_now(), session_id),
    )
    conn.commit()
    conn.close()


def delete_chat_session(db_path, session_id):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute("DELETE FROM ai_chat_messages WHERE session_id = ?", (session_id,))
    cur.execute("DELETE FROM ai_chat_sessions WHERE id = ?", (session_id,))
    conn.commit()
    conn.close()


def add_chat_message(db_path, session_id, role, content):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO ai_chat_messages (session_id, role, content, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (session_id, role, content, _now()),
    )
    cur.execute(
        """
        UPDATE ai_chat_sessions
        SET updated_at = ?
        WHERE id = ?
        """,
        (_now(), session_id),
    )
    conn.commit()
    conn.close()


def list_chat_messages(db_path, session_id, limit=100):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, role, content, created_at
        FROM ai_chat_messages
        WHERE session_id = ?
        ORDER BY id ASC
        LIMIT ?
        """,
        (session_id, limit),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def list_recent_messages(db_path, session_id, limit=12):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT role, content
        FROM ai_chat_messages
        WHERE session_id = ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (session_id, limit),
    )
    rows = cur.fetchall()
    conn.close()
    return list(reversed(rows))


def list_ai_models(db_path):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, name, api_url, api_key, model_name, system_prompt, is_active, created_at,
               updated_at
        FROM ai_models
        ORDER BY id DESC
        """
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def get_ai_model(db_path, model_id):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, name, api_url, api_key, model_name, system_prompt, is_active, created_at,
               updated_at
        FROM ai_models
        WHERE id = ?
        """,
        (model_id,),
    )
    row = cur.fetchone()
    conn.close()
    return row


def add_ai_model(db_path, name, api_url, api_key, model_name, system_prompt, is_active=1):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO ai_models
        (name, api_url, api_key, model_name, system_prompt, is_active, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (name, api_url, api_key, model_name, system_prompt, is_active, _now(), _now()),
    )
    conn.commit()
    conn.close()


def update_ai_model(
    db_path, model_id, name, api_url, api_key, model_name, system_prompt, is_active
):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE ai_models
        SET name = ?, api_url = ?, api_key = ?, model_name = ?, system_prompt = ?, is_active = ?,
            updated_at = ?
        WHERE id = ?
        """,
        (name, api_url, api_key, model_name, system_prompt, is_active, _now(), model_id),
    )
    conn.commit()
    conn.close()


def update_ai_model_status(db_path, model_id, is_active):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE ai_models
        SET is_active = ?, updated_at = ?
        WHERE id = ?
        """,
        (is_active, _now(), model_id),
    )
    conn.commit()
    conn.close()


def delete_ai_model(db_path, model_id):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute("DELETE FROM ai_token_usage WHERE model_id = ?", (model_id,))
    cur.execute("DELETE FROM ai_models WHERE id = ?", (model_id,))
    conn.commit()
    conn.close()


def record_token_usage(db_path, model_id, prompt_tokens, completion_tokens, total_tokens):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO ai_token_usage
        (model_id, prompt_tokens, completion_tokens, total_tokens, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (model_id, prompt_tokens, completion_tokens, total_tokens, _now()),
    )
    conn.commit()
    conn.close()


def sum_token_usage(db_path):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute("SELECT COALESCE(SUM(total_tokens), 0) AS total FROM ai_token_usage")
    row = cur.fetchone()
    conn.close()
    return row["total"] if row else 0


def sum_token_usage_by_model(db_path):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT model_id, COALESCE(SUM(total_tokens), 0) AS total
        FROM ai_token_usage
        GROUP BY model_id
        """
    )
    rows = cur.fetchall()
    conn.close()
    return {row["model_id"]: row["total"] for row in rows}


def sum_token_usage_for_model(db_path, model_id):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT COALESCE(SUM(total_tokens), 0) AS total
        FROM ai_token_usage
        WHERE model_id = ?
        """,
        (model_id,),
    )
    row = cur.fetchone()
    conn.close()
    return row["total"] if row else 0


def delete_results_by_job(db_path, job_id):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute("DELETE FROM crawl_results WHERE job_id = ?", (job_id,))
    conn.commit()
    conn.close()


def delete_job(db_path, job_id):
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute("DELETE FROM crawl_results WHERE job_id = ?", (job_id,))
    cur.execute("DELETE FROM crawl_jobs WHERE id = ?", (job_id,))
    conn.commit()
    conn.close()
