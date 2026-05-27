"""Advanced random selection helpers for Movie Vault Manager."""

from __future__ import annotations

import random
from collections.abc import Sequence
from typing import Any

from movie_vault.core.db import (
    count_library_items_filtered,
    get_item_ids_recently_picked,
    insert_random_history,
    list_library_items_paged,
    list_watch_statuses,
)


def _normalize_tag_input(tag_values: Sequence[str] | None) -> list[str]:
    """Normalize tag lists for filter recording."""
    if tag_values is None:
        return []

    normalized_tags: list[str] = []
    seen_keys: set[str] = set()
    for raw_value in tag_values:
        cleaned_value = str(raw_value).strip()
        if not cleaned_value:
            continue
        dedupe_key = cleaned_value.casefold()
        if dedupe_key in seen_keys:
            continue
        seen_keys.add(dedupe_key)
        normalized_tags.append(cleaned_value)

    return normalized_tags


def _normalize_watch_status_list(watch_statuses: Sequence[str] | None) -> list[str] | None:
    """Normalize a watch-status filter list while preserving empty selection."""
    if watch_statuses is None:
        return None

    valid_statuses = set(list_watch_statuses())
    normalized_statuses: list[str] = []
    seen_statuses: set[str] = set()

    for raw_value in watch_statuses:
        cleaned_value = str(raw_value).strip().lower()
        if not cleaned_value:
            continue
        if cleaned_value not in valid_statuses:
            allowed_values = ", ".join(list_watch_statuses())
            raise ValueError(
                f"Invalid watch status '{raw_value}'. Allowed values: {allowed_values}."
            )
        if cleaned_value in seen_statuses:
            continue
        seen_statuses.add(cleaned_value)
        normalized_statuses.append(cleaned_value)

    return normalized_statuses


def pick_random_item(
    hdd_uuid: str | None = None,
    active_only: bool = True,
    include_missing: bool = False,
    search_text: str | None = None,
    item_type: str | None = None,
    watch_statuses: Sequence[str] | None = None,
    tag_names: Sequence[str] | None = None,
    tag_match_mode: str = "any",
    exclude_tag_names: Sequence[str] | None = None,
    min_rating: int | None = None,
    require_videos: bool = False,
    avoid_recent: bool = True,
    avoid_recent_limit: int = 20,
    record_history: bool = True,
) -> dict[str, Any]:
    """Pick one random library item using the current advanced filters."""
    normalized_watch_statuses = _normalize_watch_status_list(watch_statuses)
    if normalized_watch_statuses == []:
        return {
            "item": None,
            "history_id": None,
            "candidate_count": 0,
            "fallback_used": False,
            "message": "No watch statuses are selected, so no items can match.",
        }

    normalized_tag_names = _normalize_tag_input(tag_names)
    normalized_exclude_tags = _normalize_tag_input(exclude_tag_names)
    normalized_tag_match_mode = tag_match_mode.strip().lower()
    normalized_avoid_recent_limit = max(int(avoid_recent_limit), 1)

    filters_dict = {
        "hdd_uuid": hdd_uuid,
        "active_only": bool(active_only),
        "include_missing": bool(include_missing),
        "search_text": search_text.strip() if isinstance(search_text, str) and search_text.strip() else None,
        "item_type": item_type,
        "watch_statuses": normalized_watch_statuses,
        "tag_names": normalized_tag_names,
        "tag_match_mode": normalized_tag_match_mode,
        "exclude_tag_names": normalized_exclude_tags,
        "min_rating": min_rating,
        "require_videos": bool(require_videos),
        "avoid_recent": bool(avoid_recent),
        "avoid_recent_limit": normalized_avoid_recent_limit,
    }
    query_filters = {
        "search_text": filters_dict["search_text"],
        "hdd_uuid": hdd_uuid,
        "active_only": active_only,
        "item_type": item_type,
        "include_missing": include_missing,
        "watch_statuses": normalized_watch_statuses,
        "tag_names": normalized_tag_names,
        "tag_match_mode": normalized_tag_match_mode,
        "exclude_tag_names": normalized_exclude_tags,
        "min_rating": min_rating,
        "require_videos": require_videos,
    }

    recent_item_ids: list[int] = []
    if avoid_recent:
        recent_item_ids = get_item_ids_recently_picked(limit=normalized_avoid_recent_limit)

    effective_exclude_ids = recent_item_ids if avoid_recent and recent_item_ids else None
    candidate_count = count_library_items_filtered(
        **query_filters,
        exclude_item_ids=effective_exclude_ids,
    )

    fallback_used = False
    message: str | None = None
    if candidate_count <= 0 and avoid_recent and recent_item_ids:
        candidate_count = count_library_items_filtered(**query_filters)
        if candidate_count > 0:
            fallback_used = True
            effective_exclude_ids = None
            message = (
                "All matching items were recently picked, so the result was selected without the recent-pick exclusion."
            )

    if candidate_count <= 0:
        return {
            "item": None,
            "history_id": None,
            "candidate_count": 0,
            "fallback_used": fallback_used,
            "message": message or "No matching items found with the current filters.",
        }

    random_offset = random.randrange(candidate_count)
    selected_rows = list_library_items_paged(
        **query_filters,
        exclude_item_ids=effective_exclude_ids,
        limit=1,
        offset=random_offset,
        include_tags=True,
    )
    if not selected_rows:
        return {
            "item": None,
            "history_id": None,
            "candidate_count": candidate_count,
            "fallback_used": fallback_used,
            "message": "No matching items found with the current filters.",
        }

    selected_item = selected_rows[0]
    history_id: int | None = None
    if record_history:
        history_id = insert_random_history(
            int(selected_item["id"]),
            filters_dict=filters_dict,
            action="picked",
        )

    return {
        "item": selected_item,
        "history_id": history_id,
        "candidate_count": candidate_count,
        "fallback_used": fallback_used,
        "message": message or "Random selection ready.",
    }
