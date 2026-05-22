import os
import json
from datetime import datetime


def build_response_entry(session_id, viewer_timestamp, query, source, tool_called, response_text, spoiler_blocked=False):
    return {
        "session_id": session_id,
        "viewer_timestamp": viewer_timestamp,
        "asked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "query": query,
        "source": source,
        "tool_called": tool_called,
        "spoiler_blocked": spoiler_blocked,
        "response": response_text
    }


def save_response(entry, filepath="responses.json"):
    
    if os.path.exists(filepath):
        with open(filepath, "r") as f:
            data = json.load(f) 
    else:
        data = []

    data.append(entry)

    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)    