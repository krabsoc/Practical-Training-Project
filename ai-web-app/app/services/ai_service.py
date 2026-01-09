import requests

_FALLBACK_STATUS = {404, 405, 410}


def normalize_api_url(api_url):
    url = (api_url or "").strip()
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"
    url = url.rstrip("/")
    if not url.endswith("/v1"):
        url = f"{url}/v1"
    return url


def build_chat_messages(system_prompt, messages_payload, message):
    messages = []
    system_prompt = (system_prompt or "").strip()
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    if messages_payload:
        for item in messages_payload:
            if not isinstance(item, dict):
                continue
            role = item.get("role")
            content = (item.get("content") or "").strip()
            if role in {"user", "assistant"} and content:
                messages.append({"role": role, "content": content})
    else:
        if message:
            messages.append({"role": "user", "content": message})
    return messages


def _extract_error_detail(exc):
    detail = ""
    resp_obj = getattr(exc, "response", None)
    if resp_obj is not None:
        try:
            detail = resp_obj.text
        except Exception:  # noqa: BLE001
            detail = ""
    if detail:
        detail = detail.strip().replace("\n", " ")[:200]
    return detail


def _should_try_responses(exc, api_url):
    if "openai.com" not in (api_url or ""):
        return False
    status = getattr(exc, "status_code", None)
    if status in _FALLBACK_STATUS:
        return True
    detail = _extract_error_detail(exc).lower()
    message = str(exc).lower()
    markers = ("chat/completions", "not found", "unsupported", "unknown")
    return any(mark in detail for mark in markers) or any(mark in message for mark in markers)


def _http_chat_request(api_url, api_key, model_name, messages, timeout):
    endpoint = f"{api_url.rstrip('/')}/chat/completions"
    payload = {
        "model": model_name,
        "messages": messages,
        "temperature": 0.2,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    resp = requests.post(endpoint, json=payload, headers=headers, timeout=timeout)
    if not resp.ok:
        raise RuntimeError(resp.text)
    data = resp.json()
    choices = data.get("choices") or []
    content = ""
    if choices:
        content = (choices[0].get("message") or {}).get("content") or ""
    return content, data.get("usage")


def request_chat(
    api_url,
    api_key,
    model_name,
    system_prompt,
    messages_payload,
    message,
    timeout=30.0,
):
    api_url = normalize_api_url(api_url)
    api_key = (api_key or "").strip()
    if not api_url or not api_key:
        raise ValueError("missing api credentials")
    messages = build_chat_messages(system_prompt, messages_payload, message)
    if not messages:
        raise ValueError("empty messages")
    try:
        return _http_chat_request(api_url, api_key, model_name, messages, timeout)
    except Exception as exc:  # noqa: BLE001
        if not _should_try_responses(exc, api_url):
            raise
        raise


def engine_status():
    return {"state": "planned", "load": 0}
