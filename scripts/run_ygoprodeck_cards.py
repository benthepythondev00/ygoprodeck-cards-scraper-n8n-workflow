#!/usr/bin/env python3
"""Run the Ygoprodeck Cards Scraper Apify Actor and save new, updated or removed cards.

Standard library only. Used by the GitHub Action and usable as a CLI.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import urllib.error
import urllib.request

DEFAULT_ENDPOINT = (
    "https://api.apify.com/v2/acts/"
    "benthepythondev~ygoprodeck-cards-scraper/run-sync-get-dataset-items"
)
ACTOR_URL = "https://apify.com/benthepythondev/ygoprodeck-cards-scraper"
DEFAULT_QUERY = "dark magician"
DEFAULT_MAX_RESULTS = 10
TRACKED_FIELDS = (
    "name",
    "card_type",
    "frame_type",
    "description",
    "atk",
    "def",
    "level",
    "race",
    "attribute",
    "archetype",
    "typeline",
    "card_images_id",
    "ygoprodeck_url",
)
SNAPSHOT_FIELDS = (
    "card_id",
    "name",
    "card_type",
    "frame_type",
    "description",
    "atk",
    "def",
    "level",
    "race",
    "attribute",
    "archetype",
    "typeline",
    "card_images_id",
    "ygoprodeck_url",
    "source",
    "scraped_at",
)


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} must be an integer, got {raw!r}") from exc


def clean(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def split_filter(value: object, *, label: str, limit: int = 20) -> list[str]:
    if isinstance(value, (list, tuple)):
        parts = [clean(item) for item in value]
    else:
        parts = [part.strip() for part in str(value or "").split(",")]
    items: list[str] = []
    for part in parts:
        if not part:
            continue
        if len(part) > 120:
            raise ValueError(f"each {label} entry must be 120 characters or fewer")
        if part.lower() not in [item.lower() for item in items]:
            items.append(part)
    if len(items) > limit:
        raise ValueError(f"{label} accepts at most {limit} entries per run")
    return items


def build_input(*, query: object = DEFAULT_QUERY, max_results: object = DEFAULT_MAX_RESULTS) -> dict:
    text = clean(query)
    if not text:
        raise ValueError("query must contain a card name or partial name such as dark magician")
    if len(text) > 300:
        raise ValueError("query must be 300 characters or fewer")
    if isinstance(max_results, bool):
        raise ValueError("max_results must be an integer between 1 and 1000")
    try:
        limit = int(max_results)
    except (TypeError, ValueError) as exc:
        raise ValueError("max_results must be an integer between 1 and 1000") from exc
    if not 1 <= limit <= 1000:
        raise ValueError("max_results must be between 1 and 1000")
    return {"query": text, "maxResults": limit}


def build_filters(
    *,
    type_filter: object = "",
    attribute_filter: object = "",
    archetype_filter: object = "",
) -> dict:
    types = split_filter(type_filter, label="type_filter")
    attributes = split_filter(attribute_filter, label="attribute_filter")
    archetypes = split_filter(archetype_filter, label="archetype_filter")
    return {
        "type_filter": ", ".join(types),
        "attribute_filter": ", ".join(attributes),
        "archetype_filter": ", ".join(archetypes),
    }


def extract_rows(response: object) -> list[object]:
    rows: object = response
    if isinstance(response, dict) and isinstance(response.get("data"), list):
        rows = response["data"]
    if isinstance(response, dict) and isinstance(response.get("items"), list):
        rows = response["items"]
    if isinstance(rows, dict):
        rows = [rows]
    return list(rows) if isinstance(rows, list) else []


def valid_rows(response: object) -> list[dict]:
    out: list[dict] = []
    for row in extract_rows(response):
        if not isinstance(row, dict) or row.get("status") == "no_results":
            continue
        if clean(row.get("id")) and clean(row.get("name")):
            out.append(row)
    return out


def normalize_card(row: dict, query: str = "") -> dict:
    raw_typeline = row.get("typeline")
    if isinstance(raw_typeline, (list, tuple)):
        typeline = ", ".join(part for part in (clean(item) for item in raw_typeline) if part)
    else:
        typeline = clean(raw_typeline)
    return {
        "card_id": clean(row.get("id")),
        "name": clean(row.get("name")),
        "card_type": clean(row.get("type")),
        "frame_type": clean(row.get("frametype")),
        "description": clean(row.get("desc")),
        "atk": clean(row.get("atk")),
        "def": clean(row.get("def")),
        "level": clean(row.get("level")),
        "race": clean(row.get("race")),
        "attribute": clean(row.get("attribute")),
        "archetype": clean(row.get("archetype")),
        "typeline": typeline,
        "card_images_id": clean(row.get("card_images_id")),
        "ygoprodeck_url": clean(row.get("ygoprodeck_url")),
        "source": clean(row.get("source")) or "YGOPRODeck cards",
        "scraped_at": clean(row.get("scraped_at")),
        "query": clean(query),
    }


def parse_cards(response: object, query: str = "") -> list[dict]:
    cards: list[dict] = []
    seen: set[str] = set()
    for row in valid_rows(response):
        card = normalize_card(row, query)
        if card["card_id"] in seen:
            continue
        seen.add(card["card_id"])
        cards.append(card)
    cards.sort(key=lambda row: (row["name"].lower(), row["card_id"]))
    return cards


def filter_cards(
    cards: list[dict],
    *,
    type_filter: object = "",
    attribute_filter: object = "",
    archetype_filter: object = "",
) -> list[dict]:
    types = [token.lower() for token in split_filter(type_filter, label="type_filter")]
    attributes = [token.lower() for token in split_filter(attribute_filter, label="attribute_filter")]
    archetypes = [token.lower() for token in split_filter(archetype_filter, label="archetype_filter")]
    out: list[dict] = []
    for card in cards:
        if types:
            haystack = f"{card.get('card_type', '')} {card.get('frame_type', '')}".lower()
            if not any(token in haystack for token in types):
                continue
        if attributes and card.get("attribute", "").lower() not in attributes:
            continue
        if archetypes:
            archetype = card.get("archetype", "").lower()
            if not any(token in archetype for token in archetypes):
                continue
        out.append(card)
    return out


def load_state(path: object) -> dict:
    text = clean(path)
    if not text:
        return {"cards": {}}
    state_path = pathlib.Path(text)
    if not state_path.is_file():
        return {"cards": {}}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {"cards": {}}
    cards = data.get("cards") if isinstance(data, dict) else None
    return {"cards": dict(cards)} if isinstance(cards, dict) else {"cards": {}}


def snapshot_of(row: dict, query: str = "") -> dict:
    snap = {field: clean(row.get(field)) for field in SNAPSHOT_FIELDS}
    snap["query"] = clean(query) or clean(row.get("query"))
    snap["first_seen"] = clean(row.get("first_seen")) or clean(row.get("scraped_at"))
    snap["last_seen"] = clean(row.get("last_seen")) or clean(row.get("scraped_at"))
    return snap


def sort_changes(changes: list[dict]) -> list[dict]:
    order = {"new": 0, "updated": 1, "removed": 2}
    return sorted(
        changes,
        key=lambda change: (
            order.get(change.get("change_type", ""), 9),
            change.get("name", "").lower(),
            change.get("card_id", ""),
        ),
    )


def detect_changes(
    candidates: list[dict],
    state: object,
    *,
    query: str,
    raw_count: int,
    raw_ids: set[str],
    max_results: int,
) -> tuple[list[dict], dict]:
    previous = dict(state.get("cards") or {}) if isinstance(state, dict) else {}
    next_cards = dict(previous)
    changes: list[dict] = []
    candidate_ids: set[str] = set()
    for row in candidates:
        card_id = row["card_id"]
        candidate_ids.add(card_id)
        scraped = clean(row.get("scraped_at"))
        prev = previous.get(card_id)
        if not isinstance(prev, dict):
            change = dict(row)
            change.update({
                "change_type": "new",
                "changed_fields": [],
                "previous": {},
                "first_seen": scraped,
                "last_seen": scraped,
                "query": clean(query),
            })
            changes.append(change)
            next_cards[card_id] = snapshot_of({**row, "first_seen": scraped, "last_seen": scraped}, query)
            continue
        changed: list[str] = []
        previous_values: dict[str, str] = {}
        for field in TRACKED_FIELDS:
            if clean(prev.get(field)) != clean(row.get(field)):
                changed.append(field)
                previous_values[field] = clean(prev.get(field))
        first_seen = clean(prev.get("first_seen")) or scraped
        if not changed:
            snap = snapshot_of(prev, clean(prev.get("query")) or query)
            snap["first_seen"] = first_seen
            snap["last_seen"] = scraped
            next_cards[card_id] = snap
            continue
        change = dict(row)
        change.update({
            "change_type": "updated",
            "changed_fields": changed,
            "previous": previous_values,
            "first_seen": first_seen,
            "last_seen": scraped,
            "query": clean(query),
        })
        changes.append(change)
        snap = snapshot_of(row, query)
        snap["first_seen"] = first_seen
        snap["last_seen"] = scraped
        next_cards[card_id] = snap
    complete_snapshot = raw_count > 0 and raw_count < max_results
    if complete_snapshot:
        for card_id in list(previous.keys()):
            if card_id in candidate_ids or card_id in raw_ids:
                continue
            prev = previous[card_id]
            if not isinstance(prev, dict):
                continue
            stored_query = clean(prev.get("query"))
            if stored_query and stored_query != clean(query):
                continue
            snap = snapshot_of(prev, stored_query or query)
            change = {field: snap.get(field, "") for field in (
                "card_id", "name", "card_type", "frame_type", "description", "atk", "def",
                "level", "race", "attribute", "archetype", "typeline", "card_images_id",
                "ygoprodeck_url", "source", "scraped_at",
            )}
            change.update({
                "change_type": "removed",
                "changed_fields": [],
                "previous": snap,
                "first_seen": clean(prev.get("first_seen")),
                "last_seen": clean(prev.get("last_seen")),
                "query": clean(query),
            })
            changes.append(change)
            next_cards.pop(card_id, None)
    return sort_changes(changes), {"cards": next_cards}


def save_state(path: object, state: dict) -> None:
    text = clean(path)
    if not text:
        return
    state_path = pathlib.Path(text)
    if state_path.parent and not state_path.parent.exists():
        state_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = state_path.with_name(state_path.name + ".tmp")
    tmp_path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp_path, state_path)


def change_counts(changes: list[dict]) -> dict[str, int]:
    counts = {"new": 0, "updated": 0, "removed": 0}
    for change in changes:
        kind = change.get("change_type")
        if kind in counts:
            counts[kind] += 1
    return counts


def format_subject(changes: list[dict]) -> str:
    if not changes:
        return "YGOPRODeck cards: 0 changes"
    counts = change_counts(changes)
    parts = [f"{counts[label]} {label}" for label in ("new", "updated", "removed") if counts[label]]
    return f"YGOPRODeck card update: {', '.join(parts)}"


def format_digest(changes: list[dict]) -> str:
    if not changes:
        return "YGOPRODeck cards: 0 changes"
    subject = format_subject(changes)
    lines: list[str] = []
    for index, change in enumerate(changes, start=1):
        status = clean(change.get("change_type")) or "change"
        changed = change.get("changed_fields") or []
        previous = change.get("previous") if isinstance(change.get("previous"), dict) else {}
        if status == "updated" and changed:
            parts: list[str] = []
            for field in changed:
                if field == "description":
                    parts.append("description changed")
                else:
                    parts.append(
                        f"{field} {clean(previous.get(field)) or '(empty)'} -> "
                        f"{clean(change.get(field)) or '(empty)'}"
                    )
            status = "updated: " + ", ".join(parts)
        meta = [
            clean(change.get("card_type")) or "unknown type",
            clean(change.get("card_id")),
            f"ATK {clean(change.get('atk'))}" if clean(change.get("atk")) else "",
            f"DEF {clean(change.get('def'))}" if clean(change.get("def")) else "",
            clean(change.get("attribute")),
            f"Level {clean(change.get('level'))}" if clean(change.get("level")) else "",
            clean(change.get("race")),
        ]
        block = [
            f"{index}. {clean(change.get('name')) or '?'} ({status})",
            " | ".join(part for part in meta if part),
        ]
        if clean(change.get("archetype")):
            block.append(f"archetype: {clean(change.get('archetype'))}")
        if clean(change.get("ygoprodeck_url")):
            block.append(f"YGOPRODeck page: {clean(change.get('ygoprodeck_url'))}")
        lines.append("\n".join(block))
    return f"{subject}\n\n" + "\n\n".join(lines) + f"\n\nPowered by {ACTOR_URL}"


def request_cards(endpoint: str, payload: dict, token: str, *, probe: bool = False, timeout: int = 300) -> object:
    url = f"{endpoint}?timeout={timeout}&format=json&clean=true"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "ygoprodeck-cards-scraper-n8n-workflow/1.0",
    }
    if probe:
        headers["X-IE-Probe"] = "1"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout + 30) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Apify Actor request failed with HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify Actor request failed: {exc.reason}") from exc
    try:
        return json.loads(body) if body.strip() else []
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Apify Actor returned non-JSON output: {body[:200]}") from exc


def write_github_output(path: str, outputs: dict[str, str]) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in outputs.items():
            if "\n" in value:
                handle.write(f"{key}<<YGOPRODECK_EOF\n{value}\nYGOPRODECK_EOF\n")
            else:
                handle.write(f"{key}={value}\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Ygoprodeck Cards Scraper Actor and save changed cards.")
    parser.add_argument("--token", default=os.environ.get("APIFY_TOKEN") or os.environ.get("YGOPRODECK_APIFY_TOKEN"))
    parser.add_argument("--query", default=os.environ.get("YGOPRODECK_QUERY", DEFAULT_QUERY))
    parser.add_argument("--max-results", type=int, default=env_int("YGOPRODECK_MAX_RESULTS", DEFAULT_MAX_RESULTS))
    parser.add_argument("--type-filter", default=os.environ.get("YGOPRODECK_TYPE_FILTER", ""))
    parser.add_argument("--attribute-filter", default=os.environ.get("YGOPRODECK_ATTRIBUTE_FILTER", ""))
    parser.add_argument("--archetype-filter", default=os.environ.get("YGOPRODECK_ARCHETYPE_FILTER", ""))
    parser.add_argument("--state-file", default=os.environ.get("YGOPRODECK_STATE_FILE", ""))
    parser.add_argument("--output", default=os.environ.get("YGOPRODECK_OUTPUT_PATH", "ygoprodeck-cards.json"))
    parser.add_argument("--github-output", default="")
    parser.add_argument("--endpoint", default=os.environ.get("YGOPRODECK_ENDPOINT", DEFAULT_ENDPOINT))
    parser.add_argument("--probe", action="store_true", help="Add the X-IE-Probe header for live QA checks")
    parser.add_argument("--dry-run", action="store_true", help="Print the Actor input and filters without a request")
    args = parser.parse_args(argv)

    try:
        payload = build_input(query=args.query, max_results=args.max_results)
        filters = build_filters(
            type_filter=args.type_filter,
            attribute_filter=args.attribute_filter,
            archetype_filter=args.archetype_filter,
        )
    except ValueError as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(json.dumps(
            {
                "endpoint": args.endpoint,
                "input": payload,
                "state_file": args.state_file,
                "filters": filters,
            },
            indent=2,
        ))
        return 0

    if not args.token:
        print("Set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2

    try:
        response = request_cards(args.endpoint, payload, args.token, probe=args.probe)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    all_cards = parse_cards(response, payload["query"])
    cards = filter_cards(all_cards, **filters)
    if args.state_file:
        state = load_state(args.state_file)
        changes, next_state = detect_changes(
            cards,
            state,
            query=payload["query"],
            raw_count=len(valid_rows(response)),
            raw_ids={card["card_id"] for card in all_cards},
            max_results=payload["maxResults"],
        )
        save_state(args.state_file, next_state)
    else:
        changes = []
        for card in cards:
            scraped = clean(card.get("scraped_at"))
            change = dict(card)
            change.update({
                "change_type": "new",
                "changed_fields": [],
                "previous": {},
                "first_seen": scraped,
                "last_seen": scraped,
                "query": payload["query"],
            })
            changes.append(change)
        changes = sort_changes(changes)

    digest = format_digest(changes)
    output_path = pathlib.Path(args.output)
    if output_path.parent and not output_path.parent.exists():
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(changes, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    counts = change_counts(changes)
    print(digest)
    print(f"\nSaved {len(changes)} changed card rows to {output_path}")
    if args.github_output:
        write_github_output(
            args.github_output,
            {
                "count": str(len(changes)),
                "new_count": str(counts["new"]),
                "updated_count": str(counts["updated"]),
                "removed_count": str(counts["removed"]),
                "digest": digest,
                "output_path": str(output_path),
            },
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
