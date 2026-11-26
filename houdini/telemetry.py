
import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path


LOG_PATH = Path("data/events.jsonl")


class Telemetry:
    def __init__(self):
        self.lock = threading.Lock()
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    def new_session(self):
        return uuid.uuid4().hex

    def record(self, session_id, event_type, **details):
        event = {
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),
            "session_id": session_id,
            "event": event_type,
            **details
        }

        line = json.dumps(event, default=str)

        with self.lock:
            with LOG_PATH.open(
                "a", encoding="utf-8"
            ) as file:
                file.write(line + "\n")

        print(f"[{event_type.upper()}] {details}", flush=True)


telemetry = Telemetry()
