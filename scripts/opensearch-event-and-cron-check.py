#!/usr/bin/env python3
"""Inspect recent OpenSearch logs and verify the latest scheduled cron run."""

import argparse
import base64
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

IST = ZoneInfo("Asia/Kolkata")
SCHEDULE_DAYS = {2, 6}  # Wednesday and Sunday
SCHEDULE_TIME = (14, 30)
DEFAULT_CRON_QUERY = "cron OR scheduled OR scheduler"


def setting(name, default=None):
    return os.environ.get(name, default)


def positive_int(name, default, minimum=1):
    raw_value = setting(name, str(default))
    try:
        value = int(raw_value)
    except ValueError as error:
        raise ValueError(f"{name} must be an integer, got {raw_value!r}") from error
    if value < minimum:
        raise ValueError(f"{name} must be at least {minimum}")
    return value


def iso_utc(value):
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def build_auth_headers():
    api_key = setting("OPENSEARCH_API_KEY")
    bearer_token = setting("OPENSEARCH_BEARER_TOKEN")
    username = setting("OPENSEARCH_USERNAME")
    password = setting("OPENSEARCH_PASSWORD")
    if (api_key or bearer_token) and (username or password):
        raise ValueError("Configure only one OpenSearch authentication method")
    if api_key and bearer_token:
        raise ValueError("Configure only one of OPENSEARCH_API_KEY and OPENSEARCH_BEARER_TOKEN")
    if bool(username) != bool(password):
        raise ValueError("Set both OPENSEARCH_USERNAME and OPENSEARCH_PASSWORD for basic auth")

    if api_key:
        return {"Authorization": f"ApiKey {api_key}"}
    if bearer_token:
        return {"Authorization": f"Bearer {bearer_token}"}
    if username:
        credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
        return {"Authorization": f"Basic {credentials}"}
    return {}


def search(endpoint, index, query, headers, timeout):
    encoded_index = quote(index, safe=",*_-")
    url = f"{endpoint.rstrip('/')}/{encoded_index}/_search"
    request = Request(
        url,
        data=json.dumps(query).encode(),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read())
    except HTTPError as error:
        response_body = error.read().decode(errors="replace")[:1000]
        raise RuntimeError(
            f"OpenSearch returned HTTP {error.code} for index {index!r}: {response_body}"
        ) from error
    except URLError as error:
        raise RuntimeError(f"Could not connect to OpenSearch: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("OpenSearch returned invalid JSON") from error

    hits = result.get("hits", {}).get("hits")
    if not isinstance(hits, list):
        raise RuntimeError("OpenSearch response did not contain hits.hits")
    return hits


def range_query(field, start, end):
    return {"range": {field: {"gte": iso_utc(start), "lte": iso_utc(end)}}}


def longest_text(value, path="$"):
    if isinstance(value, str):
        return (path, value)
    if isinstance(value, dict):
        children = ((f"{path}.{key}", child) for key, child in value.items())
    elif isinstance(value, list):
        children = ((f"{path}[{index}]", child) for index, child in enumerate(value))
    else:
        return (path, "")
    return max(
        (longest_text(child, child_path) for child_path, child in children),
        key=lambda item: len(item[1]),
        default=(path, ""),
    )


def recent_events(endpoint, index, field, lookback_hours, limit, headers, timeout):
    now = datetime.now(timezone.utc)
    query = {
        "size": limit,
        "track_total_hits": False,
        "sort": [{field: {"order": "desc", "unmapped_type": "date"}}],
        "query": {"bool": {"filter": [range_query(field, now - timedelta(hours=lookback_hours), now)]}},
    }
    return search(endpoint, index, query, headers, timeout), now


def latest_scheduled_run(now):
    local_now = now.astimezone(IST)
    for days_ago in range(8):
        candidate_date = local_now.date() - timedelta(days=days_ago)
        if candidate_date.weekday() not in SCHEDULE_DAYS:
            continue
        candidate = datetime(
            candidate_date.year,
            candidate_date.month,
            candidate_date.day,
            SCHEDULE_TIME[0],
            SCHEDULE_TIME[1],
            tzinfo=IST,
        )
        if candidate <= local_now:
            return candidate
    raise RuntimeError("Could not determine the most recent scheduled run")


def cron_status(endpoint, index, field, cron_query, window_minutes, headers, timeout, now):
    scheduled = latest_scheduled_run(now)
    start = scheduled - timedelta(minutes=window_minutes)
    end = scheduled + timedelta(minutes=window_minutes)
    query = {
        "size": 1,
        "track_total_hits": False,
        "sort": [{field: {"order": "desc", "unmapped_type": "date"}}],
        "query": {
            "bool": {
                "filter": [range_query(field, start, end)],
                "must": [{"query_string": {"query": cron_query}}],
            }
        },
    }
    hits = search(endpoint, index, query, headers, timeout)
    print(f"\nCron check: Wednesday and Sunday at 2:30 PM IST (±{window_minutes} minutes)")
    print(f"Search query: {cron_query}")
    print(f"Expected run window: {start.isoformat()} to {end.isoformat()}")
    if hits:
        hit = hits[0]
        print(
            "PASS: matching cron activity found at "
            f"{hit.get('_source', {}).get(field, 'timestamp unavailable')} "
            f"(index={hit.get('_index', '?')}, id={hit.get('_id', '?')})"
        )
        return 0
    if now <= end.astimezone(timezone.utc):
        print("PENDING: no matching log yet; the expected run window is still open.")
        return 2
    print("FAIL: no matching cron activity was found in the latest expected run window.")
    return 1


def main():
    parser = argparse.ArgumentParser(
        description="Search recent OpenSearch logs for large text dumps and check the latest Wednesday/Sunday cron run.",
        epilog=(
            "Example: OPENSEARCH_URL=https://opensearch.example OPENSEARCH_INDEX='logs-*' "
            "CRON_QUERY='batch-worker' python3 scripts/opensearch-event-and-cron-check.py\n"
            "Required: OPENSEARCH_URL and OPENSEARCH_INDEX. Optional auth: OPENSEARCH_API_KEY, "
            "OPENSEARCH_BEARER_TOKEN, or OPENSEARCH_USERNAME with OPENSEARCH_PASSWORD. "
            "Set OPENSEARCH_TIME_FIELD (default @timestamp), CRON_QUERY (default broad cron/scheduler terms), "
            "CRON_WINDOW_MINUTES (default 30), EVENTS_LOOKBACK_HOURS (default 96), "
            "EVENTS_SEARCH_LIMIT (default 1000), EVENTS_TO_SHOW (default 10), "
            "MIN_TEXT_CHARS (default 1000), PREVIEW_CHARS (default 1000), and "
            "OPENSEARCH_TIMEOUT_SECONDS (default 30) as needed."
        ),
    )
    parser.parse_args()

    endpoint = setting("OPENSEARCH_URL")
    index = setting("OPENSEARCH_INDEX")
    if not endpoint or not index:
        parser.error("set OPENSEARCH_URL and OPENSEARCH_INDEX")
    if not endpoint.startswith(("https://", "http://")):
        parser.error("OPENSEARCH_URL must begin with http:// or https://")

    try:
        field = setting("OPENSEARCH_TIME_FIELD", "@timestamp")
        lookback_hours = positive_int("EVENTS_LOOKBACK_HOURS", 96)
        search_limit = positive_int("EVENTS_SEARCH_LIMIT", 1000)
        events_to_show = positive_int("EVENTS_TO_SHOW", 10)
        min_text_chars = positive_int("MIN_TEXT_CHARS", 1000, minimum=0)
        preview_chars = positive_int("PREVIEW_CHARS", 1000)
        timeout = positive_int("OPENSEARCH_TIMEOUT_SECONDS", 30)
        window_minutes = positive_int("CRON_WINDOW_MINUTES", 30, minimum=0)
        headers = build_auth_headers()
        hits, now = recent_events(
            endpoint, index, field, lookback_hours, search_limit, headers, timeout
        )
        print(
            f"Recent OpenSearch events from {index!r} "
            f"(last {lookback_hours} hours; scanned {len(hits)} documents):"
        )
        records = []
        for hit in hits:
            source = hit.get("_source", {})
            path, text = longest_text(source)
            records.append((hit, source.get(field, "timestamp unavailable"), path, text))

        large_events = [record for record in records if len(record[3]) >= min_text_chars]
        if large_events:
            print(
                f"Large text events (at least {min_text_chars} characters; "
                f"showing up to {events_to_show}):"
            )
            records_to_show = large_events[:events_to_show]
        elif records:
            print(
                f"No event contains a text field of at least {min_text_chars} characters; "
                f"showing the latest {min(events_to_show, len(records))} events:"
            )
            records_to_show = records[:events_to_show]
        else:
            print("No events found in the requested lookback period.")
            records_to_show = []

        for hit, timestamp, path, text in records_to_show:
            print(
                f"\n- {timestamp} | index={hit.get('_index', '?')} | id={hit.get('_id', '?')} "
                f"| longest_text={len(text)} chars at {path}"
            )
            if len(text) >= min_text_chars:
                preview = text[:preview_chars]
                if len(text) > preview_chars:
                    preview += "..."
                print(f"  text preview: {preview!r}")

        return cron_status(
            endpoint,
            index,
            field,
            setting("CRON_QUERY", DEFAULT_CRON_QUERY),
            window_minutes,
            headers,
            timeout,
            now,
        )
    except (ValueError, RuntimeError, ZoneInfoNotFoundError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
