#!/usr/bin/env python3
import csv
import json
import os
import sys
import time
from typing import Any

import requests

BASE = os.getenv("BASE", "http://localhost:8000")
ADMIN_TOKEN = os.getenv("ADMIN_API_TOKEN") or os.getenv("ADMIN_TOKEN")
INPUT_CSV = os.getenv("CSV", "recipients.csv")
OUT_CSV = os.getenv("OUT", "campaign_results.csv")

# Tuning
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "50"))  # rows per progress print (not a bulk API)
QPS = float(os.getenv("QPS", "8"))  # max messages/sec (best effort)
RETRIES = int(os.getenv("RETRIES", "3"))  # retries per send
TIMEOUT_S = float(os.getenv("TIMEOUT", "20"))  # HTTP timeout (sec)
BACKOFF0 = float(os.getenv("BACKOFF0", "1.0"))  # base backoff (sec)

HEADERS = {
    "authorization": f"Bearer {ADMIN_TOKEN}" if ADMIN_TOKEN else "",
    "content-type": "application/json",
}

if not ADMIN_TOKEN:
    print("ERROR: ADMIN_API_TOKEN/ADMIN_TOKEN missing in env.", file=sys.stderr)
    sys.exit(2)


def now_ms() -> int:
    return round(time.time() * 1000)


def throttle_sleep(start_ms: int, sent_count: int) -> None:
    """Simple leaky-bucket throttle using QPS."""
    if QPS <= 0:
        return
    spacing = 1.0 / QPS
    elapsed = time.time() - (start_ms / 1000.0)
    expected = sent_count * spacing
    if expected > elapsed:
        time.sleep(expected - elapsed)


def build_payload(row: dict[str, str]) -> dict[str, Any]:
    to = (row.get("to") or "").strip()
    text = (row.get("text") or "").strip()
    if not to:
        raise ValueError("Missing 'to'")

    # Simple templating for text using {colname}
    if text:
        try:
            text = text.format(**row)
        except (KeyError, ValueError):
            # ignore formatting error; send raw
            pass
        return {"type": "text", "to": [to], "text": text}

    # Otherwise try template
    tname = (row.get("template_name") or "").strip()
    tlang = (row.get("template_lang") or "en_US").strip()
    if not tname:
        raise ValueError("No text and no template_name")

    # Build template components (body text params only)
    params: list[dict[str, Any]] = []
    if "name" in row and row["name"]:
        params.append({"type": "text", "text": row["name"]})
    for i in range(1, 11):
        key = f"p{i}"
        val = (row.get(key) or "").strip()
        if val:
            params.append({"type": "text", "text": val})

    return {
        "type": "template",
        "to": [to],
        "template": {
            "name": tname,
            "language": tlang,
            "components": [{"type": "body", "parameters": params}] if params else [],
        },
    }


def _parse_retry_after(val: str | None, default_wait: float) -> float:
    if not val:
        return default_wait
    try:
        return float(val)
    except ValueError:
        # sometimes Retry-After is a date; fallback
        return default_wait


def send_one(payload: dict[str, Any]) -> dict[str, Any]:
    url = f"{BASE}/internal/send"
    attempt = 0
    backoff = BACKOFF0
    while True:
        attempt += 1
        try:
            r = requests.post(url, headers=HEADERS, json=payload, timeout=TIMEOUT_S)
        except requests.RequestException as e:
            if attempt > RETRIES:
                return {"ok": False, "error": f"network:{e.__class__.__name__}"}
            time.sleep(backoff)
            backoff = min(backoff * 2, 30)
            continue

        # 429: honor Retry-After
        if r.status_code == 429 and attempt <= RETRIES:
            wait = _parse_retry_after(r.headers.get("Retry-After"), backoff)
            time.sleep(wait)
            backoff = min(backoff * 2, 30)
            continue

        # 5xx: retry with backoff
        if 500 <= r.status_code < 600 and attempt <= RETRIES:
            time.sleep(backoff)
            backoff = min(backoff * 2, 30)
            continue

        # Parse response
        try:
            data = r.json()
        except ValueError:
            return {"ok": False, "error": f"http:{r.status_code}", "body": r.text[:300]}

        # If "ok": true but results[0] has "error", normalize to a failure
        if data.get("ok") is True:
            res = data.get("results") or []
            if res and isinstance(res[0], dict) and "error" in res[0]:
                return {"ok": False, "error": res[0]["error"]}
            return data

        return data


def main() -> None:
    start = now_ms()
    sent_ok = 0
    out_rows: list[dict[str, Any]] = []

    # Load CSV
    try:
        with open(INPUT_CSV, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = [r for r in reader if any((r.get(k) or "").strip() for k in (reader.fieldnames or []))]
    except FileNotFoundError:
        print(f"ERROR: CSV file not found: {INPUT_CSV}", file=sys.stderr)
        sys.exit(2)

    total = len(rows)
    print(f"Loaded {total} rows from {INPUT_CSV}")

    for i, row in enumerate(rows, 1):
        # throttle per-QPS
        throttle_sleep(start, sent_ok)

        # payload
        try:
            payload = build_payload(row)  # type: ignore[arg-type]
        except (KeyError, ValueError) as e:
            out_rows.append({**row, "status": "skip", "message_id": "", "reason": str(e)})
            if i % BATCH_SIZE == 0 or i == total:
                print(f"[{i}/{total}] sent_ok={sent_ok}")
            continue

        # send
        resp = send_one(payload)
        ok = bool(resp.get("ok"))
        status = "ok" if ok else "fail"
        reason = ""
        msg_id = ""

        if ok and "results" in resp and resp["results"]:
            try:
                result0 = resp["results"][0]
                if "messages" in result0 and result0["messages"]:
                    msg_id = result0["messages"][0].get("id", "")
            except (KeyError, IndexError, TypeError):
                pass
        else:
            # capture reason
            reason = json.dumps(resp.get("error", resp), ensure_ascii=False)

        out_rows.append({**row, "status": status, "message_id": msg_id, "reason": reason})
        if ok:
            sent_ok += 1

        if i % BATCH_SIZE == 0 or i == total:
            print(f"[{i}/{total}] sent_ok={sent_ok}")

    # Write results
    fieldnames = list(out_rows[0].keys()) if out_rows else ["to", "text", "status", "message_id", "reason"]
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as wf:
        w = csv.DictWriter(wf, fieldnames=fieldnames)
        w.writeheader()
        for r in out_rows:
            w.writerow(r)

    print(f"Done. OK={sent_ok}/{total}. Results -> {OUT_CSV}")


if __name__ == "__main__":
    main()
