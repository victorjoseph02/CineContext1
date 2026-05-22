"""
debug_scene.py
--------------
Inspection tool. Shows exactly what data the agent sees at any timestamp.
Run separately: python debug_scene.py
"""

import json
from scene_state import strip_spoiler_fields, build_scene_state, parse_timestamp

with open("data/clip1_darknight_interrogation_scene.json", "r") as f:
    scene_data = json.load(f)

scene_data = strip_spoiler_fields(scene_data)

print("\n🔍 CineContext — Scene State Inspector")
print("=" * 55)
timestamp_input = input("Enter timestamp to inspect (HH:MM:SS or MM:SS): ").strip()
current_seconds = parse_timestamp(timestamp_input)
scene_state = build_scene_state(scene_data, timestamp_input)

print(f"\n✅ Scene state at: {timestamp_input} ({current_seconds}s)")


# ── BASIC INFO ────────────────────────────────────────────
print("\n" + "=" * 55)
print("  BASIC INFO")
print("=" * 55)
print(f"  Film          : {scene_state['film']} ({scene_state['year']})")
print(f"  Scene         : {scene_state['scene_title']}")
print(f"  Film position : {scene_state['film_position']}")
print(f"  Viewer at     : {scene_state['viewer_position']}")
print(f"  Location      : {scene_state['location']}")
print(f"  Time of day   : {scene_state['time_of_day']}")


# ── BACKSTORY ─────────────────────────────────────────────
print("\n" + "=" * 55)
print("  BACKSTORY")
print("=" * 55)
print(f"\n  {scene_state['backstory']}")


# ── STORY SO FAR ──────────────────────────────────────────
print("\n" + "=" * 55)
print("  STORY SO FAR (dynamic summary)")
print("=" * 55)
print(f"\n  {scene_state['story_so_far']}")


# ── CHARACTERS ────────────────────────────────────────────
print("\n" + "=" * 55)
print(f"  CHARACTERS PRESENT ({len(scene_state['characters_present'])} found)")
print("=" * 55)
if scene_state["characters_present"]:
    for char in scene_state["characters_present"]:
        print(f"\n  {char['name']} — played by {char['played_by']}")
        for k, v in char.get("appearance", {}).items():
            print(f"    {k}: {v}")
else:
    print("\n  None visible at this timestamp.")


# ── OBJECTS ───────────────────────────────────────────────
print("\n" + "=" * 55)
print(f"  OBJECTS VISIBLE ({len(scene_state['objects_visible'])} found)")
print("=" * 55)
if scene_state["objects_visible"]:
    for obj in scene_state["objects_visible"]:
        print(f"\n  {obj['name']}")
        print(f"    {obj['description']}")
else:
    print("\n  None visible at this timestamp.")


# ── SEGMENTS ──────────────────────────────────────────────
total = len(scene_data.get("scenes", []))
seen = len(scene_state["scene_segments_seen"])
print("\n" + "=" * 55)
print(f"  SEGMENTS ({seen} of {total} visible)")
print("=" * 55)

for i, segment in enumerate(scene_state["scene_segments_seen"]):
    seg_type = segment["type"].upper()
    start = segment.get("timestamp_start", "?")
    end = segment.get("timestamp_end", segment.get("current_position", "?"))
    print(f"\n  Segment {i+1} — {seg_type}  [{start} → {end}]")

    if segment["type"] == "complete":
        print(f"  Summary: {segment.get('action_summary', '')[:200]}")

    dialogue_key = "dialogue" if segment["type"] == "complete" else "dialogue_so_far"
    dialogues = segment.get(dialogue_key, [])
    print(f"  Dialogue ({len(dialogues)} lines):")
    for line in dialogues:
        print(f"    [{line['timestamp']}] {line['speaker']}: \"{line['line']}\"")


# ── EXCLUDED SEGMENTS ─────────────────────────────────────
print("\n" + "=" * 55)
print("  EXCLUDED (future segments)")
print("=" * 55)
excluded = 0
for segment in scene_data.get("scenes", []):
    if parse_timestamp(segment["timestamp_start"]) >= current_seconds:
        excluded += 1
        print(f"\n  ✗ [{segment['timestamp_start']} → {segment['timestamp_end']}]")
        print(f"    {segment.get('action_summary', '')[:120]}...")
if excluded == 0:
    print("\n  None — all segments visible.")


# ── FULL JSON ─────────────────────────────────────────────
print("\n" + "=" * 55)
show = input("\nShow full scene_state JSON? (y/n): ").strip().lower()
if show == "y":
    print(json.dumps(scene_state, indent=2))

print("\n" + "=" * 55)
print("  Inspection complete.")
print("=" * 55 + "\n")