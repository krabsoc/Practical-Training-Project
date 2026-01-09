import json
import sqlite3
from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    session,
    current_app,
    Response,
    jsonify,
    stream_with_context,
)

from app.services import ai_service, crawler_service, deep_crawl_service, system_service
from app.utils import db_utils

bp = Blueprint("main", __name__)


def _is_authed():
    return bool(session.get("user"))


@bp.route("/", methods=["GET"])
def index():
    if _is_authed():
        return redirect(url_for("main.dashboard"))
    return redirect(url_for("main.login"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    error = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        if username == "admin" and password == "admin123":
            session["user"] = {"username": username}
            return redirect(url_for("main.dashboard"))
        error = "用户名或密码错误"
    return render_template("login.html", error=error)


@bp.route("/dashboard", methods=["GET"])
def dashboard():
    if not _is_authed():
        return redirect(url_for("main.login"))
    return render_template("dashboard.html")


@bp.route("/dashboard/stats", methods=["GET"])
def dashboard_stats():
    if not _is_authed():
        return jsonify({"error": "unauthorized"}), 401
    db_path = current_app.config["DATABASE_PATH"]
    total_data = db_utils.count_collect_items(db_path)
    total_crawlers = db_utils.count_sources(db_path, active_only=False)
    active_crawlers = db_utils.count_sources(db_path, active_only=True)
    model = db_utils.get_active_ai_model(db_path)
    token_24h = db_utils.sum_token_usage_since(db_path, hours=24)
    engine_state = "运行中" if model else "未配置"
    engine_load = min(100, int(token_24h / 200))
    trend = db_utils.collect_trend(db_path, days=7)
    sources = db_utils.source_distribution(db_path, limit=8)
    return jsonify(
        {
            "total_data": total_data,
            "total_crawlers": total_crawlers,
            "active_crawlers": active_crawlers,
            "engine_state": engine_state,
            "engine_load": engine_load,
            "trend": trend,
            "sources": sources,
        }
    )


@bp.route("/dashboard/system", methods=["GET"])
def dashboard_system():
    if not _is_authed():
        return jsonify({"error": "unauthorized"}), 401
    return jsonify(system_service.get_system_stats())


@bp.route("/crawler", methods=["GET"])
def crawler_manage():
    if not _is_authed():
        return redirect(url_for("main.login"))
    db_path = current_app.config["DATABASE_PATH"]
    sources = db_utils.list_sources(db_path)
    return render_template("crawler_manage.html", sources=sources)


@bp.route("/crawler/add", methods=["POST"])
def crawler_add():
    if not _is_authed():
        return redirect(url_for("main.login"))
    name = request.form.get("name", "").strip()
    code = request.form.get("code", "").strip().lower()
    base_url = request.form.get("base_url", "").strip()
    crawler_type = request.form.get("crawler_type", "").strip()
    identifier = request.form.get("identifier", "").strip()
    script_path = request.form.get("script_path", "").strip()
    remark = request.form.get("remark", "").strip()
    if name and code and base_url:
        db_path = current_app.config["DATABASE_PATH"]
        try:
            db_utils.add_source(
                db_path, name, code, base_url, crawler_type, identifier, script_path, remark
            )
        except sqlite3.IntegrityError:
            pass
    return redirect(url_for("main.crawler_manage"))


@bp.route("/crawler/run", methods=["POST"])
def crawler_run():
    if not _is_authed():
        return redirect(url_for("main.login"))
    source_code = request.form.get("source_code", "baidu").strip().lower()
    query = request.form.get("query", "").strip()
    limit = int(request.form.get("limit", "10"))
    if not query:
        return redirect(url_for("main.crawler_manage"))
    db_path = current_app.config["DATABASE_PATH"]
    job_id = db_utils.create_job(db_path, source_code, query)
    try:
        results = crawler_service.run_crawler(source_code, query, limit=limit)
        if results:
            db_utils.save_results(db_path, job_id, results, query=query, source_code=source_code)
            db_utils.finish_job(db_path, job_id, "success", len(results))
        else:
            db_utils.finish_job(db_path, job_id, "empty", 0, "未解析到结果")
    except Exception as exc:  # noqa: BLE001
        db_utils.finish_job(db_path, job_id, "failed", 0, str(exc))
    return redirect(url_for("main.crawler_manage"))


@bp.route("/crawler/results/<int:job_id>", methods=["GET"])
def crawler_results(job_id):
    if not _is_authed():
        return redirect(url_for("main.login"))
    db_path = current_app.config["DATABASE_PATH"]
    job = db_utils.get_job(db_path, job_id)
    results = db_utils.list_results_by_job(db_path, job_id, limit=50)
    return render_template("crawler_results.html", job=job, results=results)


@bp.route("/collect", methods=["GET"])
def collect_manage():
    if not _is_authed():
        return redirect(url_for("main.login"))
    db_path = current_app.config["DATABASE_PATH"]
    sources = db_utils.list_sources(db_path)
    return render_template("collect_manage.html", sources=sources)


@bp.route("/collect/stream", methods=["GET"])
def collect_stream():
    if not _is_authed():
        return Response("unauthorized", status=401)
    query = request.args.get("query", "").strip()
    limit = int(request.args.get("limit", "10"))
    limit = max(1, min(limit, 50))
    sources_param = request.args.get("sources", "").strip()
    source_codes = [code for code in sources_param.split(",") if code]
    if not query or not source_codes:
        return Response("invalid request", status=400)
    db_path = current_app.config["DATABASE_PATH"]
    sources = {row["code"]: row["name"] for row in db_utils.list_sources(db_path)}

    def stream():
        yield _sse_event({"type": "start"})
        for code in source_codes:
            try:
                results = crawler_service.run_crawler(code, query, limit=limit)
                for item in results:
                    item["query"] = query
                    item["source_code"] = code
                    item["source_name"] = sources.get(code, code)
                    item["timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    yield _sse_event({"type": "item", "item": item})
            except Exception as exc:  # noqa: BLE001
                yield _sse_event({"type": "error", "source": code, "message": str(exc)})
        yield _sse_event({"type": "done"})

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return Response(stream_with_context(stream()), mimetype="text/event-stream", headers=headers)


@bp.route("/collect/save", methods=["POST"])
def collect_save():
    if not _is_authed():
        return jsonify({"saved": 0}), 401
    payload = request.get_json(silent=True) or {}
    items = payload.get("items", [])
    if not items:
        return jsonify({"saved": 0})
    db_path = current_app.config["DATABASE_PATH"]
    result = db_utils.save_collect_items(db_path, items)
    return jsonify(result)


@bp.route("/crawler/delete/<int:job_id>", methods=["POST"])
def crawler_delete(job_id):
    if not _is_authed():
        return redirect(url_for("main.login"))
    db_path = current_app.config["DATABASE_PATH"]
    db_utils.delete_job(db_path, job_id)
    return redirect(url_for("main.crawler_manage"))


@bp.route("/crawler/results/<int:job_id>/delete", methods=["POST"])
def crawler_results_delete(job_id):
    if not _is_authed():
        return redirect(url_for("main.login"))
    db_path = current_app.config["DATABASE_PATH"]
    db_utils.delete_job(db_path, job_id)
    return redirect(url_for("main.crawler_manage"))


@bp.route("/data", methods=["GET"])
def data_manage():
    if not _is_authed():
        return redirect(url_for("main.login"))
    keyword = request.args.get("q", "").strip()
    page = int(request.args.get("page", "1"))
    per_page = 10
    page = max(1, page)
    db_path = current_app.config["DATABASE_PATH"]
    total = db_utils.count_collect_items(db_path, keyword=keyword)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = min(page, total_pages)
    offset = (page - 1) * per_page
    rows = db_utils.list_collect_items(db_path, keyword=keyword, offset=offset, limit=per_page)
    return render_template(
        "data_manage.html",
        items=rows,
        keyword=keyword,
        page=page,
        total_pages=total_pages,
        total=total,
    )


@bp.route("/data/delete", methods=["POST"])
def data_delete():
    if not _is_authed():
        return redirect(url_for("main.login"))
    ids = request.form.getlist("ids")
    ids = [i for i in ids if i.isdigit()]
    if ids:
        db_path = current_app.config["DATABASE_PATH"]
        db_utils.delete_collect_items(db_path, ids)
    return redirect(url_for("main.data_manage"))


@bp.route("/data/deep", methods=["POST"])
def data_deep():
    if not _is_authed():
        return redirect(url_for("main.login"))
    return redirect(url_for("main.data_manage"))


@bp.route("/ai-reports", methods=["GET"])
def ai_reports():
    if not _is_authed():
        return redirect(url_for("main.login"))
    return render_template("ai_reports.html")


@bp.route("/big-screen", methods=["GET"])
def big_screen():
    if not _is_authed():
        return redirect(url_for("main.login"))
    return render_template("big_screen.html")


@bp.route("/big-screen/data", methods=["GET"])
def big_screen_data():
    if not _is_authed():
        return jsonify({"error": "unauthorized"}), 401
    db_path = current_app.config["DATABASE_PATH"]
    collect = db_utils.collect_counts_summary(db_path)
    sources = db_utils.source_distribution(db_path, limit=6)
    trend = db_utils.collect_trend(db_path, days=7)
    queries = db_utils.top_queries(db_path, limit=8)
    deep_summary = db_utils.deep_collect_summary(db_path)
    chat_summary = db_utils.chat_summary(db_path)
    radar = db_utils.industry_radar(db_path)
    model = db_utils.get_active_ai_model(db_path)
    ai_state = "在线" if model else "未配置"
    ai_depth = 0
    if deep_summary["total"]:
        ai_depth = int((deep_summary["success"] / deep_summary["total"]) * 100)
    return jsonify(
        {
            "collect": collect,
            "sources": sources,
            "trend": trend,
            "queries": queries,
            "deep_summary": deep_summary,
            "chat_summary": chat_summary,
            "radar": radar,
            "ai_state": ai_state,
            "ai_depth": ai_depth,
        }
    )


@bp.route("/ai-reports/sessions", methods=["GET"])
def ai_report_sessions():
    if not _is_authed():
        return jsonify({"error": "unauthorized"}), 401
    db_path = current_app.config["DATABASE_PATH"]
    rows = db_utils.list_chat_sessions(db_path)
    return jsonify(
        [
            {
                "id": row["id"],
                "title": row["title"],
                "is_saved": row["is_saved"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]
    )


@bp.route("/ai-reports/sessions/create", methods=["POST"])
def ai_report_session_create():
    if not _is_authed():
        return jsonify({"error": "unauthorized"}), 401
    payload = request.get_json(silent=True) or {}
    title = (payload.get("title") or "").strip() or "新对话"
    db_path = current_app.config["DATABASE_PATH"]
    session_id = db_utils.create_chat_session(db_path, title)
    return jsonify({"id": session_id, "title": title})


@bp.route("/ai-reports/sessions/<int:session_id>", methods=["GET"])
def ai_report_session_messages(session_id):
    if not _is_authed():
        return jsonify({"error": "unauthorized"}), 401
    db_path = current_app.config["DATABASE_PATH"]
    session = db_utils.get_chat_session(db_path, session_id)
    if not session:
        return jsonify({"error": "not found"}), 404
    messages = db_utils.list_chat_messages(db_path, session_id)
    return jsonify(
        {
            "session": {
                "id": session["id"],
                "title": session["title"],
                "is_saved": session["is_saved"],
            },
            "messages": [
                {"id": msg["id"], "role": msg["role"], "content": msg["content"]}
                for msg in messages
            ],
        }
    )


@bp.route("/ai-reports/sessions/<int:session_id>/save", methods=["POST"])
def ai_report_session_save(session_id):
    if not _is_authed():
        return jsonify({"error": "unauthorized"}), 401
    db_path = current_app.config["DATABASE_PATH"]
    if not db_utils.get_chat_session(db_path, session_id):
        return jsonify({"error": "not found"}), 404
    db_utils.save_chat_session(db_path, session_id)
    return jsonify({"saved": True})


@bp.route("/ai-reports/sessions/<int:session_id>/delete", methods=["POST"])
def ai_report_session_delete(session_id):
    if not _is_authed():
        return jsonify({"error": "unauthorized"}), 401
    db_path = current_app.config["DATABASE_PATH"]
    if not db_utils.get_chat_session(db_path, session_id):
        return jsonify({"error": "not found"}), 404
    db_utils.delete_chat_session(db_path, session_id)
    return jsonify({"deleted": True})


@bp.route("/ai-reports/send", methods=["POST"])
def ai_report_send():
    if not _is_authed():
        return jsonify({"error": "unauthorized"}), 401
    payload = request.get_json(silent=True) or {}
    session_id = int(payload.get("session_id", 0))
    message = (payload.get("message") or "").strip()
    if not session_id or not message:
        return jsonify({"error": "invalid"}), 400
    db_path = current_app.config["DATABASE_PATH"]
    session = db_utils.get_chat_session(db_path, session_id)
    if not session:
        return jsonify({"error": "not found"}), 404
    model = db_utils.get_active_ai_model(db_path)
    if not model:
        return jsonify({"error": "未配置可用的AI模型"}), 400
    history = db_utils.list_recent_messages(db_path, session_id, limit=12)
    messages_payload = [{"role": row["role"], "content": row["content"]} for row in history]
    try:
        reply, usage = ai_service.request_chat(
            model["api_url"],
            model["api_key"],
            model["model_name"],
            model["system_prompt"],
            messages_payload,
            message,
        )
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 502
    db_utils.add_chat_message(db_path, session_id, "user", message)
    db_utils.add_chat_message(db_path, session_id, "assistant", reply or "无响应")
    if session["title"] == "新对话":
        db_utils.update_chat_session_title(db_path, session_id, message[:20])
    return jsonify({"reply": reply or "无响应", "usage": usage})


def _deep_collect_single(db_path, item, model):
    url = item["url"]
    raw_content = ""
    ai_content = ""
    status = "failed"
    message = ""
    try:
        if not model:
            raise RuntimeError("未配置可用的AI模型")
        raw_content = deep_crawl_service.fetch_content(url, timeout=30)
        if not raw_content:
            status = "empty"
            message = "未获取到页面内容"
        else:
            if model:
                prompt = (
                    "请从以下网页HTML内容中提取正文，保持原文，不要改写、不要总结：\n"
                    f"{raw_content[:12000]}"
                )
                ai_content, _usage = ai_service.request_chat(
                    model["api_url"],
                    model["api_key"],
                    model["model_name"],
                    model["system_prompt"],
                    [],
                    prompt,
                )
            status = "success"
    except Exception as exc:  # noqa: BLE001
        status = "failed"
        message = str(exc)[:200]
    deep_id = db_utils.upsert_deep_collect(
        db_path,
        item["id"],
        url,
        item["title"],
        raw_content,
        ai_content,
        status,
        message,
    )
    return {
        "item_id": item["id"],
        "deep_id": deep_id,
        "status": status,
        "message": message,
    }


@bp.route("/data/deep/stream", methods=["GET"])
def data_deep_stream():
    if not _is_authed():
        return Response("unauthorized", status=401)
    ids_param = request.args.get("ids", "").strip()
    ids = [i for i in ids_param.split(",") if i.isdigit()]
    if not ids:
        return Response("invalid request", status=400)
    db_path = current_app.config["DATABASE_PATH"]
    items = db_utils.list_collect_items_by_ids(db_path, ids)
    model = db_utils.get_active_ai_model(db_path)

    def stream():
        total = len(items)
        yield _sse_event({"type": "start", "total": total})
        success = 0
        failed = 0
        for idx, item in enumerate(items, start=1):
            result = _deep_collect_single(db_path, item, model)
            if result["status"] == "success":
                success += 1
            else:
                failed += 1
            yield _sse_event(
                {
                    "type": "progress",
                    "index": idx,
                    "total": total,
                    "status": result["status"],
                    "message": result["message"],
                    "item_id": result["item_id"],
                    "deep_id": result["deep_id"],
                }
            )
        yield _sse_event({"type": "done", "success": success, "failed": failed})

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return Response(stream_with_context(stream()), mimetype="text/event-stream", headers=headers)


@bp.route("/deep-collects", methods=["GET"])
def deep_collects():
    if not _is_authed():
        return redirect(url_for("main.login"))
    keyword = request.args.get("q", "").strip()
    page = int(request.args.get("page", "1"))
    item_id = request.args.get("item_id", "").strip()
    item_id = int(item_id) if item_id.isdigit() else None
    per_page = 10
    page = max(1, page)
    db_path = current_app.config["DATABASE_PATH"]
    total = db_utils.count_deep_collects(db_path, keyword=keyword, item_id=item_id)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = min(page, total_pages)
    offset = (page - 1) * per_page
    rows = db_utils.list_deep_collects(
        db_path, keyword=keyword, offset=offset, limit=per_page, item_id=item_id
    )
    return render_template(
        "deep_collects.html",
        items=rows,
        keyword=keyword,
        page=page,
        total_pages=total_pages,
        total=total,
        item_id=item_id or "",
    )


@bp.route("/deep-collects/delete", methods=["POST"])
def deep_collects_delete():
    if not _is_authed():
        return redirect(url_for("main.login"))
    ids = request.form.getlist("ids")
    ids = [i for i in ids if i.isdigit()]
    if ids:
        db_path = current_app.config["DATABASE_PATH"]
        db_utils.delete_deep_collects(db_path, ids)
    return redirect(url_for("main.deep_collects"))


@bp.route("/deep-collects/update", methods=["POST"])
def deep_collects_update():
    if not _is_authed():
        return redirect(url_for("main.login"))
    deep_id = int(request.form.get("id", "0") or 0)
    if not deep_id:
        return redirect(url_for("main.deep_collects"))
    db_path = current_app.config["DATABASE_PATH"]
    deep = db_utils.get_deep_collect(db_path, deep_id)
    if not deep:
        return redirect(url_for("main.deep_collects"))
    title = request.form.get("title", "").strip() or deep["title"]
    raw_content = request.form.get("raw_content", "")
    ai_content = request.form.get("ai_content", "")
    status = request.form.get("status", "").strip() or deep["status"]
    message = request.form.get("message", "").strip()
    db_utils.update_deep_collect(db_path, deep_id, title, raw_content, ai_content, status, message)
    return redirect(url_for("main.deep_collects"))


@bp.route("/deep-collects/detail/<int:deep_id>", methods=["GET"])
def deep_collects_detail(deep_id):
    if not _is_authed():
        return jsonify({"error": "unauthorized"}), 401
    db_path = current_app.config["DATABASE_PATH"]
    deep = db_utils.get_deep_collect(db_path, deep_id)
    if not deep:
        return jsonify({"error": "not found"}), 404
    return jsonify(
        {
            "id": deep["id"],
            "title": deep["title"] or "",
            "url": deep["url"] or "",
            "status": deep["status"] or "",
            "message": deep["message"] or "",
            "raw_content": deep["raw_content"] or "",
            "ai_content": deep["ai_content"] or "",
        }
    )


@bp.route("/ai-models", methods=["GET"])
def ai_models():
    if not _is_authed():
        return redirect(url_for("main.login"))
    db_path = current_app.config["DATABASE_PATH"]
    models = db_utils.list_ai_models(db_path)
    token_total = db_utils.sum_token_usage(db_path)
    token_by_model = db_utils.sum_token_usage_by_model(db_path)
    return render_template(
        "ai_models.html", models=models, token_total=token_total, token_by_model=token_by_model
    )


@bp.route("/ai-models/update", methods=["POST"])
def ai_models_update():
    if not _is_authed():
        return redirect(url_for("main.login"))
    model_id = int(request.form.get("id", "0") or 0)
    if not model_id:
        return redirect(url_for("main.ai_models"))
    db_path = current_app.config["DATABASE_PATH"]
    model = db_utils.get_ai_model(db_path, model_id)
    if not model:
        return redirect(url_for("main.ai_models"))
    name = request.form.get("name", "").strip() or model["name"]
    api_url = request.form.get("api_url", "").strip() or model["api_url"]
    api_url = ai_service.normalize_api_url(api_url)
    api_key = request.form.get("api_key", "").strip() or model["api_key"]
    model_name = request.form.get("model_name", "").strip() or model["model_name"]
    system_prompt = request.form.get("system_prompt")
    if system_prompt is None:
        system_prompt = model["system_prompt"] or ""
    is_active = 1 if request.form.get("is_active") == "1" else 0
    db_utils.update_ai_model(
        db_path, model_id, name, api_url, api_key, model_name, system_prompt, is_active
    )
    return redirect(url_for("main.ai_models"))


@bp.route("/ai-models/toggle", methods=["POST"])
def ai_models_toggle():
    if not _is_authed():
        return redirect(url_for("main.login"))
    model_id = int(request.form.get("id", "0") or 0)
    is_active = 1 if request.form.get("is_active") == "1" else 0
    if model_id:
        db_path = current_app.config["DATABASE_PATH"]
        db_utils.update_ai_model_status(db_path, model_id, is_active)
    return redirect(url_for("main.ai_models"))


@bp.route("/ai-models/delete", methods=["POST"])
def ai_models_delete():
    if not _is_authed():
        return redirect(url_for("main.login"))
    model_id = int(request.form.get("id", "0") or 0)
    if model_id:
        db_path = current_app.config["DATABASE_PATH"]
        db_utils.delete_ai_model(db_path, model_id)
    return redirect(url_for("main.ai_models"))


@bp.route("/ai-models/test", methods=["POST"])
def ai_models_test():
    if not _is_authed():
        return jsonify({"error": "unauthorized"}), 401
    payload = request.get_json(silent=True) or {}
    model_id = int(payload.get("model_id", 0))
    message = (payload.get("message") or "").strip()
    messages_payload = payload.get("messages") or []
    if not model_id or (not message and not messages_payload):
        return jsonify({"error": "invalid"}), 400
    db_path = current_app.config["DATABASE_PATH"]
    model = db_utils.get_ai_model(db_path, model_id)
    if not model:
        return jsonify({"error": "not found"}), 404
    if not model["is_active"]:
        return jsonify({"error": "模型已停用"}), 400
    api_url = ai_service.normalize_api_url(model["api_url"])
    api_key = (model["api_key"] or "").strip()
    if not api_url or not api_key:
        return jsonify({"error": "API URL 或 Key 未配置"}), 400
    try:
        content, usage = ai_service.request_chat(
            api_url,
            api_key,
            model["model_name"],
            model["system_prompt"],
            messages_payload,
            message,
        )
    except ValueError as exc:
        err_text = str(exc)
        if "missing api credentials" in err_text:
            return jsonify({"error": "API URL 或 Key 未配置"}), 400
        if "empty messages" in err_text:
            return jsonify({"error": "empty messages"}), 400
        return jsonify({"error": "invalid request"}), 400
    except Exception as exc:  # noqa: BLE001
        err_name = exc.__class__.__name__
        err_msg = str(exc).strip()
        status = getattr(exc, "status_code", None)
        detail = ""
        resp_obj = getattr(exc, "response", None)
        if resp_obj is not None:
            try:
                detail = resp_obj.text
            except Exception:  # noqa: BLE001
                detail = ""
        if detail:
            detail = detail.strip().replace("\n", " ")[:280]
        status_text = f" ({status})" if status else ""
        message = err_msg or err_name
        extra = f" - {detail}" if detail else ""
        return (
            jsonify(
                {
                    "error": f"连接失败{status_text}: {message}{extra}",
                    "status": status,
                }
            ),
            502,
        )

    def _usage_value(obj, key, fallback=0):
        if obj is None:
            return None
        if isinstance(obj, dict):
            return obj.get(key, fallback)
        return getattr(obj, key, fallback)

    prompt_tokens = _usage_value(usage, "prompt_tokens", None)
    if prompt_tokens is None:
        prompt_tokens = _usage_value(usage, "input_tokens", 0)
    completion_tokens = _usage_value(usage, "completion_tokens", None)
    if completion_tokens is None:
        completion_tokens = _usage_value(usage, "output_tokens", 0)
    total_tokens = _usage_value(usage, "total_tokens", None)
    if total_tokens is None:
        total_tokens = (prompt_tokens or 0) + (completion_tokens or 0)

    token_total = None
    model_total = None
    if usage:
        db_utils.record_token_usage(
            db_path,
            model_id,
            prompt_tokens or 0,
            completion_tokens or 0,
            total_tokens or 0,
        )
        token_total = db_utils.sum_token_usage(db_path)
        model_total = db_utils.sum_token_usage_for_model(db_path, model_id)
    return jsonify(
        {
            "reply": content,
            "usage": {
                "prompt_tokens": prompt_tokens or 0,
                "completion_tokens": completion_tokens or 0,
                "total_tokens": total_tokens or 0,
            }
            if usage
            else None,
            "token_total": token_total,
            "model_total": model_total,
        }
    )


def _sse_event(payload):
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("main.login"))
