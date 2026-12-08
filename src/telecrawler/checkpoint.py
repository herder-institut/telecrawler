import json
import os
import tempfile
import time

from collections import deque
from pathlib import Path

from .serialization import to_json_safe, validate_json_data

def save_checkpoints(
    queue: deque,
    visited: set,
    crawled: dict,
    discovered: dict,
    seen: set,
    results: list,
    path: str | Path = "checkpoint.json",
) -> None:
    """Save crawler state atomically as JSON.

    A uniquely named temporary file is written in the checkpoint directory
    first. Afterwards it replaces the previous checkpoint atomically.

    Windows may temporarily lock files while they are indexed, scanned by
    antivirus software, or opened by another application. Therefore the
    replacement is retried several times.
    """
    checkpoint_path = Path(path)
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)

    raw_checkpoint = {
        "queue": list(queue),
        "visited": list(visited),
        "crawled": crawled,
        "discovered": discovered,
        "seen": [list(item) for item in seen],
        "results": results,
    }

    checkpoint = to_json_safe(raw_checkpoint)
    validate_json_data(checkpoint, context="checkpoint")

    temporary_path: Path | None = None

    try:
        file_descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{checkpoint_path.name}.",
            suffix=".tmp",
            dir=checkpoint_path.parent,
        )
        temporary_path = Path(temporary_name)

        with os.fdopen(file_descriptor, "w", encoding="utf-8") as file:
            json.dump(
                checkpoint,
                file,
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
            )
            file.flush()
            os.fsync(file.fileno())

        # WinError 5 can occur when checkpoint.json is briefly locked.
        max_attempts = 8

        for attempt in range(max_attempts):
            try:
                os.replace(temporary_path, checkpoint_path)
                temporary_path = None  # Successfully moved; do not delete it.
                return

            except PermissionError as exc:
                if attempt == max_attempts - 1:
                    raise PermissionError(
                        f"Could not update checkpoint: {checkpoint_path}. "
                        "Close applications accessing the file and make sure "
                        "that no second crawler is running."
                    ) from exc

                # 0.1, 0.2, 0.4, then no more than 0.5 seconds.
                time.sleep(min(0.1 * (2 ** attempt), 0.5))

    finally:
        # Delete our temporary file only when it was not moved successfully.
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

def load_checkpoint(
    path: str | Path = "checkpoint.json",
):
    """Load a valid crawler checkpoint.

    Invalid or incomplete checkpoint files are renamed so that the crawler can
    start with a fresh state.
    """

    checkpoint_path = Path(path)

    if not checkpoint_path.exists():
        return None

    try:
        with checkpoint_path.open("r", encoding="utf-8") as file:
            checkpoint = json.load(file)

    except json.JSONDecodeError as exc:
        invalid_path = checkpoint_path.with_suffix(
            checkpoint_path.suffix + ".invalid"
        )

        print(
            f"Checkpoint ist beschädigt und kann nicht geladen werden: {exc}"
        )

        invalid_path.unlink(missing_ok=True)
        checkpoint_path.replace(invalid_path)

        print(f"Beschädigter Checkpoint wurde verschoben nach: {invalid_path}")
        return None

    except OSError as exc:
        print(f"Checkpoint konnte nicht gelesen werden: {exc}")
        return None

    try:
        queue = deque(
            tuple(item)
            for item in checkpoint["queue"]
        )

        visited = set(checkpoint["visited"])

        crawled = {
            int(key): value
            for key, value in checkpoint["crawled"].items()
        }

        discovered = checkpoint["discovered"]

        seen = {
            tuple(item)
            for item in checkpoint["seen"]
        }

        results = checkpoint["results"]

    except (KeyError, TypeError, ValueError) as exc:
        print(f"No valid format for Checkpoint: {exc}")
        return None

    return (
        queue,
        visited,
        crawled,
        discovered,
        seen,
        results,
    )