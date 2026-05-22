#scene_state.py
def parse_timestamp(timestamp_str):
    """Convert HH:MM:SS or MM:SS to total seconds."""
    parts = timestamp_str.strip().split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    elif len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1])
    else:
        raise ValueError(f"Invalid timestamp: '{timestamp_str}'. Use HH:MM:SS or MM:SS.")


def strip_spoiler_fields(scene_data):
    """
    Remove future-revealing fields at load time.
    Agent never sees these regardless of prompt.
    """
    if "scene_position_in_film" in scene_data:
        scene_data["scene_position_in_film"].pop("what_is_about_to_happen", None)
        scene_data["scene_position_in_film"].pop("scene_significance_in_story", None)
    if "core_dynamics" in scene_data:
        scene_data["core_dynamics"].pop("outcome", None)
    scene_data.pop("scene_conflict", None)
    return scene_data


def filter_dialogues(dialogue_list, current_seconds):
    """Return only dialogue lines spoken at or before current_seconds."""
    return [
        line for line in dialogue_list
        if parse_timestamp(line["timestamp"]) <= current_seconds
    ]


def filter_scenes_by_timestamp(scene_data, current_seconds):
    """
    Filter scenes array by viewer position.

    Complete segment  → include everything
    Partial segment   → include filtered dialogue only
    Future segment    → excluded
    """
    filtered = []

    for segment in scene_data.get("scenes", []):
        seg_start = parse_timestamp(segment["timestamp_start"])
        seg_end = parse_timestamp(segment["timestamp_end"])

        if seg_end <= current_seconds:
            filtered.append({
                "type": "complete",
                "timestamp_start": segment["timestamp_start"],
                "timestamp_end": segment["timestamp_end"],
                "action_summary": segment.get("action_summary", ""),
                "dialogue": segment.get("dialogue", []),
                "visuals": segment.get("visuals", ""),
                "mood": segment.get("mood", ""),
                "sound": segment.get("sound", "")
            })

        elif seg_start < current_seconds < seg_end:
            filtered.append({
                "type": "partial",
                "timestamp_start": segment["timestamp_start"],
                "current_position": f"{current_seconds // 3600:02}:{(current_seconds % 3600) // 60:02}:{current_seconds % 60:02}",
                "dialogue_so_far": filter_dialogues(segment.get("dialogue", []), current_seconds)
            })

    return filtered


def name_matches(speaker, char_name):
    """
    Partial name matching — "Gordon" matches "Commissioner Gordon",
    "Joker" matches "The Joker".
    Needed because dialogue speakers use short names but
    characters array uses full names.
    """
    s = speaker.lower().strip()
    c = char_name.lower().strip()
    return s in c or c in s


def derive_characters_present(scene_data, filtered_scenes):
    """
    Collect speaker names from filtered dialogue.
    Match against full character entries using partial name matching.
    Returns only name, played_by, appearance — no behavior field
    (behavior describes full arc including future actions).
    """
    mentioned = set()

    for segment in filtered_scenes:
        if segment["type"] == "complete":
            for line in segment.get("dialogue", []):
                mentioned.add(line.get("speaker", "").strip())
            action = segment.get("action_summary", "")
            for char in scene_data.get("characters", []):
                if char["name"] in action:
                    mentioned.add(char["name"])
        elif segment["type"] == "partial":
            for line in segment.get("dialogue_so_far", []):
                mentioned.add(line.get("speaker", "").strip())

    result = []
    for char in scene_data.get("characters", []):
        if any(name_matches(m, char["name"]) for m in mentioned):
            result.append({
                "name": char["name"],
                "played_by": char.get("played_by", ""),
                "appearance": char.get("appearance", {})
            })
    return result


def derive_objects_visible(scene_data, filtered_scenes):
    """
    Find objects visible so far by searching:
    1. Complete segment visuals and action summaries
    2. Room details (objects always present in the room)
    3. Dialogue text (objects mentioned in conversation)
    """
    visible_text = ""

    for segment in filtered_scenes:
        if segment["type"] == "complete":
            visible_text += segment.get("visuals", "") + " "
            visible_text += segment.get("action_summary", "") + " "

    visible_text += scene_data.get("location", {}).get("room_details", "") + " "

    for segment in filtered_scenes:
        dialogue_key = "dialogue" if segment["type"] == "complete" else "dialogue_so_far"
        for line in segment.get(dialogue_key, []):
            visible_text += line.get("line", "") + " "

    result = []
    for obj in scene_data.get("objects", []):
        obj_name = obj.get("name", "")
        if any(word.lower() in visible_text.lower()
               for word in obj_name.split() if len(word) > 3):
            result.append({
                "name": obj_name,
                "description": obj.get("description", "")
            })
    return result


def build_dynamic_summary(filtered_scenes):
    """
    Build story_so_far from completed action summaries
    and partial segment dialogue. No LLM needed.
    """
    parts = []

    for segment in filtered_scenes:
        if segment["type"] == "complete":
            action = segment.get("action_summary", "")
            if action:
                parts.append(action)
        elif segment["type"] == "partial":
            dialogues = segment.get("dialogue_so_far", [])
            if dialogues:
                speakers = list(dict.fromkeys(d["speaker"] for d in dialogues))
                last_line = dialogues[-1]["line"]
                parts.append(
                    f"{' and '.join(speakers)} are in conversation. "
                    f"Last line spoken: \"{last_line}\""
                )

    return " ".join(parts) if parts else "Scene just started."


def build_scene_state(scene_data, timestamp_str):
    """
    Master function. Returns minimal scene_state dict
    with only what the agent needs to answer questions.
    """
    current_seconds = parse_timestamp(timestamp_str)
    filtered_scenes = filter_scenes_by_timestamp(scene_data, current_seconds)

    return {
        "film": scene_data.get("film"),
        "year": scene_data.get("year"),
        "scene_title": scene_data.get("scene_title"),
        "film_position": scene_data.get("scene_position_in_film", {}).get(
            "approximate_timestamp_in_full_film", ""
        ),
        "viewer_position": timestamp_str,
        "location": scene_data.get("location", {}).get("place", ""),
        "time_of_day": scene_data.get("location", {}).get("time_of_day", ""),
        "backstory": scene_data.get("scene_position_in_film", {}).get("what_just_happened", ""),
        "story_so_far": build_dynamic_summary(filtered_scenes),
        "characters_present": derive_characters_present(scene_data, filtered_scenes),
        "objects_visible": derive_objects_visible(scene_data, filtered_scenes),
        "scene_segments_seen": filtered_scenes,
        "clip_id": scene_data.get("clip_id", "unknown")
        
    }