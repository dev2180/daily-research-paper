"""The topic list behind the radar. Edited by hand or by the set_topic workflow.

Title grammar handled by apply_command():
  topic: game engines                          keywords default to the name
  topic: game engines | godot, unreal engine   explicit search phrases
  topic: remove game engines
"""
import json
import re
from typing import Any

TOPICS_PATH = "topics.json"
MAX_TOPICS = 12
MAX_KEYWORDS = 10
# Titles come from a public issue form and end up in search queries, so keep
# them to plain words. Everything else is dropped rather than escaped.
_UNSAFE = re.compile(r"[^\w\s+#.\-]", re.UNICODE)


def _clean(text: str, limit: int) -> str:
    return " ".join(_UNSAFE.sub(" ", text).split())[:limit].strip()


def load_topics(path: str = TOPICS_PATH) -> list[dict[str, Any]]:
    """Valid topics only. A broken file means no radar, never a broken digest."""
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f).get("topics", [])
    except (OSError, json.JSONDecodeError, AttributeError) as e:
        print(f"[topics] unreadable ({e}) -- radar skipped")
        return []
    topics = []
    for t in raw if isinstance(raw, list) else []:
        if isinstance(t, dict) and str(t.get("name", "")).strip():
            topics.append({**t, "keywords": t.get("keywords") or [t["name"]]})
    return topics[:MAX_TOPICS]


def apply_command(title: str, path: str = TOPICS_PATH) -> str:
    """Apply one issue title to topics.json. Returns the message for the user."""
    body = re.sub(r"^\s*topic:\s*", "", title, flags=re.IGNORECASE)
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    topics = data.setdefault("topics", [])

    removing = re.match(r"remove\s+(.+)", body, flags=re.IGNORECASE)
    if removing:
        name = _clean(removing.group(1), 60)
        kept = [t for t in topics if t["name"].lower() != name.lower()]
        if len(kept) == len(topics):
            return f"No topic called \"{name}\". Watching: {', '.join(t['name'] for t in topics)}."
        data["topics"] = kept
        message = f"Stopped watching \"{name}\"."
    else:
        name_part, _, kw_part = body.partition("|")
        name = _clean(name_part, 60)
        if not name:
            return "No topic name found. Use a title like: topic: game engines"
        keywords = [k for k in (_clean(k, 50) for k in kw_part.split(",")) if k][:MAX_KEYWORDS]
        if not keywords:
            # "game engines" should also match "game engine".
            keywords = [name] + ([name[:-1]] if name.endswith("s") and not name.endswith("ss") else [])
        existing = next((t for t in topics if t["name"].lower() == name.lower()), None)
        if existing:
            if not kw_part.strip():
                return f"Already watching \"{existing['name']}\"."
            existing.clear()
            existing.update({"name": name, "keywords": keywords})
            message = f"Updated \"{name}\". Searching for: {', '.join(keywords)}."
        elif len(topics) >= MAX_TOPICS:
            return f"Already at the {MAX_TOPICS}-topic limit. Remove one first."
        else:
            topics.append({"name": name, "keywords": keywords})
            message = f"Now watching \"{name}\". Searching for: {', '.join(keywords)}. It appears from the next run."

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return message


if __name__ == "__main__":
    import os
    print(apply_command(os.environ["TITLE"]))
