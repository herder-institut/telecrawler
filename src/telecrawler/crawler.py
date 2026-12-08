import asyncio
import base64
import json
import math

import os
import tempfile
import time

from collections import deque
from collections.abc import Mapping
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from typing import Any

from telethon import TelegramClient, errors
from telethon.tl.types import (
    MessageEntityMention,
    MessageEntityTextUrl,
    MessageEntityUrl,
    PeerChannel,
    PeerUser,
)

from .config import get_config

def to_json_safe(
    value: Any,
    active_ids: set[int] | None = None,
) -> Any:
    """Convert a value recursively into JSON-compatible data.

    Telethon objects are converted through their ``to_dict()`` method.
    Unknown objects are represented by their type and textual representation.
    Circular references are detected and marked.
    """

    if active_ids is None:
        active_ids = set()

    # Bereits JSON-kompatible primitive Werte
    if value is None or isinstance(value, (str, bool, int)):
        return value

    if isinstance(value, float):
        if math.isfinite(value):
            return value

        return {
            "__type__": "float",
            "value": str(value),
        }

    # Datumswerte
    if isinstance(value, (datetime, date)):
        return value.isoformat()

    # Enums
    if isinstance(value, Enum):
        return to_json_safe(value.value, active_ids)

    # Dateisystempfade
    if isinstance(value, Path):
        return str(value)

    # Binärdaten
    if isinstance(value, bytes):
        return {
            "__type__": "bytes",
            "base64": base64.b64encode(value).decode("ascii"),
        }

    object_id = id(value)

    if object_id in active_ids:
        return {
            "__type__": type(value).__name__,
            "__circular_reference__": True,
        }

    active_ids.add(object_id)

    try:
        # Telethon-TL-Objekte bieten üblicherweise to_dict().
        to_dict_method = getattr(value, "to_dict", None)

        if callable(to_dict_method):
            try:
                converted = to_dict_method()
                return to_json_safe(converted, active_ids)
            except Exception as exc:
                return {
                    "__type__": type(value).__name__,
                    "__conversion_error__": str(exc),
                    "repr": repr(value),
                }

        # Dictionaries und ähnliche Mapping-Typen
        if isinstance(value, Mapping):
            return {
                str(key): to_json_safe(item, active_ids)
                for key, item in value.items()
            }

        # Listen, Tupel und Mengen
        if isinstance(value, (list, tuple, set, frozenset)):
            return [
                to_json_safe(item, active_ids)
                for item in value
            ]

        # Unbekannte Objekte zumindest als Text übernehmen
        return {
            "__type__": type(value).__name__,
            "repr": repr(value),
        }

    finally:
        active_ids.discard(object_id)

def validate_json_data(value: Any, context: str = "data") -> None:
    """Validate that a value can be encoded as standards-compliant JSON."""

    try:
        json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise TypeError(
            f"{context} is not JSON serializable: {exc}"
        ) from exc

async def login() -> None:
    """Login to Telegram using the configured API credentials."""
    config = get_config()
    api_id = config.telegram.api_id
    api_hash = config.telegram.api_hash

    async with TelegramClient("session", api_id, api_hash):
        pass


async def logout() -> None:
    """Logout from Telegram and delete the session file."""
    config = get_config()
    api_id = config.telegram.api_id
    api_hash = config.telegram.api_hash

    async with TelegramClient("session", api_id, api_hash) as client:
        await client.log_out()


def handle_forward(fwd, depth, discovered) -> dict:
    """Extract metadata from a forwarded Telegram message."""

    fwd_info = {
        "source_type": "forward",
        "timestamp": (
            fwd.date.isoformat()
            if getattr(fwd, "date", None) is not None
            else None
        ),
    }

    from_id = getattr(fwd, "from_id", None)
    from_name = getattr(fwd, "from_name", None)

    if from_id is None:
        name = from_name or "Unknown / hidden forward source"

        discovered[name] = {
            "channel_name": name,
            "channel_type": "private_or_hidden",
            "source": "forward",
            "depth": depth + 1,
        }

        fwd_info.update({
            "channel_name": name,
            "channel_type": "private_or_hidden",
        })

        return fwd_info

    if isinstance(from_id, PeerChannel):
        channel_id = from_id.channel_id

        discovered[channel_id] = {
            "id": channel_id,
            "channel_name": from_name,
            "peer_type": "PeerChannel",
            "depth": depth + 1,
            "source": "forward",
        }

        fwd_info.update({
            "id": channel_id,
            "channel_name": from_name,
            "peer_type": "PeerChannel",
            "depth": depth + 1,
            "source": "forward",
        })

    elif isinstance(from_id, PeerUser):
        user_id = from_id.user_id

        discovered[user_id] = {
            "id": user_id,
            "user_name": from_name,
            "peer_type": "PeerUser",
            "depth": depth + 1,
            "source": "forward",
        }

        fwd_info.update({
            "id": user_id,
            "user_name": from_name,
            "peer_type": "PeerUser",
            "depth": depth + 1,
            "source": "forward",
        })

    else:
        fwd_info["peer_type"] = type(from_id).__name__
        fwd_info["from_id"] = to_json_safe(from_id)
        fwd_info["channel_name"] = from_name

    return fwd_info

    
def handle_mentions(msg, depth, discovered) -> list:
    """Extract user mentions from a Telegram message.

    Searches the message entities for username mentions, adds discovered
    usernames to the ``discovered`` dictionary, and returns metadata for each
    mention found in the message.

    Args:
        msg: Telegram message to inspect.
        depth: Current crawl depth. Discovered mentions are stored with
            ``depth + 1``.
        discovered: Dictionary of discovered channels and users. This dictionary
            is updated in place.

    Returns:
        A list of dictionaries containing metadata for each mention.
    """

    mentions = []

    if not msg.entities:
        return mentions
    
    for entity in msg.entities:
        if isinstance(entity, MessageEntityMention):
            text = msg.raw_text
            username = text[entity.offset : entity.offset + entity.length].lstrip("@")
            mentions_info = {
                "source_type" : "mention",
                "username" : username,
                "original_channel" : msg.chat_id,
                "message_id" : msg.id
            }
            mentions.append(mentions_info)
            discovered[username] = {
                "username" : username,
                "source" : "mention",
                "depth" : depth +1
            }
    return mentions


def handle_links(msg, depth, discovered) -> list:
    """Extract links from a Telegram message.

    Detects plain URLs and text URLs in the message entities. All extracted
    links are returned, while Telegram links containing ``t.me`` are also added
    to the ``discovered`` dictionary for later crawling.

    Args:
        msg: Telegram message to inspect.
        depth: Current crawl depth. Discovered Telegram links are stored with
            ``depth + 1``.
        discovered: Dictionary of discovered channels and users. This dictionary
            is updated in place.

    Returns:
        A list of dictionaries containing metadata for each extracted link.
    """

    links = []

    if not msg.entities:
        return links
    
    for entity in msg.entities:
        if isinstance(entity, MessageEntityUrl):
            text = msg.raw_text
            link = text[entity.offset: entity.offset + entity.length]
            link_info = {
                "source_type" : "link",
                "url" : link,
                "original_channel" : msg.chat_id,
                "message_id" : msg.id
            }
            links.append(link_info)
            if "t.me" in link:
                link_channel = link.split("t.me/")
                discovered[link_channel[1]] = {
                    "source_type" : "link",
                    "url" : link,
                    "depth" : depth +1  
                }
        elif isinstance(entity, MessageEntityTextUrl):
            link = entity.url
            link_info = {
                "source_type" : "link",
                "url" : link,
                "original_channel" : msg.chat_id,
                "message_id" : msg.id
            }
            links.append(link_info)
            if "t.me" in link:
                link_channel = link.split("t.me/")
                discovered[link_channel[1]] = {
                    "source_type" : "link",
                    "url" : link,
                    "depth" : depth +1  
                }
    return links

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
        # A unique temp name avoids collisions with previous .tmp files or
        # another accidentally running crawler process.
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
        print(f"Checkpoint besitzt ein ungültiges Format: {exc}")
        return None

    return (
        queue,
        visited,
        crawled,
        discovered,
        seen,
        results,
    )

async def crawl(max_depth: int, resume: bool = False) -> list:
    """Crawl Telegram channels for configured keywords.

    Starts from the configured seed channels, searches messages containing
    the configured keywords, and recursively discovers additional channels and
    users through forwards, mentions, and Telegram links up to ``max_depth``.

    If a checkpoint file exists, the crawler restores the previous state and
    resumes the crawl from that ceckpoint. During execution, the current crawl
    state is saved so the crawl can be resumed after an interruption.

    Args:
        max_depth: Maximum crawl depth for discovered channels and users.

    Returns:
        A list containing three elements:

        * ``results``: Matching messages and their metadata.
        * ``crawled``: Information about successfully crawled channels.
        * ``discovered``: Information about discovered channels and users.
    """

    config = get_config()
    channels = set(config.crawler.channels)
    keywords = set(config.crawler.keywords)
    
    api_id = config.telegram.api_id
    api_hash = config.telegram.api_hash

    async with TelegramClient("session", api_id, api_hash) as client:

        checkpoint_path = Path("checkpoint.json")
        temporary_checkpoint_path = Path("checkpoint.json.tmp")

        if not resume:
            checkpoint_path.unlink(missing_ok=True)
            temporary_checkpoint_path.unlink(missing_ok=True)
            checkpoint = None
        else:
            checkpoint = load_checkpoint()
        
        if checkpoint:
            queue, visited, crawled, discovered, seen, results = checkpoint
            print("Resuming from checkpoint...")
        else:
            queue = deque((c, 0, "seed") for c in channels)
            results, seen, visited, crawled, discovered = [], set(), set(), {}, {}

        while queue:

            channel, depth, source = queue.popleft()
            if depth > max_depth:
                continue

            try:
                entity = await client.get_entity(channel)

                if entity.id in visited:
                    continue

            except (
                errors.ChannelInvalidError,
                errors.UsernameInvalidError,
                errors.UsernameNotOccupiedError,
            ) as exc:
                print(f"Channel nicht gefunden oder ungültig: {channel}: {exc}")
                continue

            except errors.FloodWaitError as exc:
                print(
                    f"Flood-Wait für {channel}: "
                    f"{exc.seconds} Sekunden"
                )

                # Channel wieder vorne in die Warteschlange legen.
                queue.appendleft((
                    channel,
                    depth,
                    source,
                ))

                save_checkpoints(
                    queue,
                    visited,
                    crawled,
                    discovered,
                    seen,
                    results,
                )

                await asyncio.sleep(exc.seconds)
                continue

            except errors.ChannelPrivateError:
                print(f"Privater Channel, wird übersprungen: {channel}")

                discovered[str(channel)] = {
                    "channel_name": str(channel),
                    "Channel_Type": "private",
                    "depth": depth,
                    "source": source,
                }

                continue

            visited.add(entity.id)

            crawled[entity.id] = {
                "id": entity.id,
                "channel_name": getattr(entity, "title", None),
                "username": getattr(entity, "username", None),
                "depth": depth,
                "source": source,
            }
            
            channel_title = getattr(
                entity,
                "title",
                getattr(entity, "username", str(entity.id)),
            )

            print(f"Crawl: {channel_title} (Depth={depth})")

            for keyword in keywords:

                async for msg in client.iter_messages(entity, search=keyword):

                    key = (msg.chat_id, msg.id)

                    if key in seen:
                        continue

                    seen.add(key)

                    raw_hit = {
                        "Channel_ID": msg.chat_id,
                        "Channel_Name": channel_title,
                        "Channel_Username": getattr(entity, "username", None),

                        "Keyword": keyword,

                        "Message_ID": msg.id,
                        "Message": msg.message,

                        # Reaktionen
                        "Reactions": getattr(msg, "reactions", None),
                        "Reactions_possible": getattr(
                            msg,
                        "reactions_are_possible",
                        None,
                        ),

                        # Absender
                        "Message_from": getattr(msg, "from_id", None),
                        "Message_Author": getattr(msg, "post_author", None),

                        # Datumsangaben
                        "Message_Date": getattr(msg, "date", None),
                        "Message_Date_edit": getattr(msg, "edit_date", None),

                        "Message_Edit_hide": getattr(msg, "edit_hide", None),
                        "Message_grouped_ID": getattr(msg, "grouped_id", None),

                        # Medien
                        "Media": getattr(msg, "media", None),
                        "Photo": getattr(msg, "photo", None),
                        "Document": getattr(msg, "document", None),
                        "Audio": getattr(msg, "audio", None),
                        "Video": getattr(msg, "video", None),
                        "Gif": getattr(msg, "gif", None),
                        "Sticker": getattr(msg, "sticker", None),

                        # Nachrichtentypen
                        "Message_Type_Post": getattr(msg, "post", None),
                        "Message_Type_Suggested_Post": getattr(
                            msg,
                            "suggested_post",
                            None,
                        ),
                        "Message_Type_Legacy": getattr(msg, "legacy", None),
                        "Message_Type_via_Bot": getattr(msg, "via_bot_id", None),
                        "Message_Type_via_Business_Bot": getattr(
                            msg,
                            "via_business_bot_id",
                            None,
                        ),
                        "Message_Type_Restriction": getattr(
                            msg,
                            "restriction_reason",
                            None,
                        ),
                        "Message_Type_Scheduled_Message": getattr(
                            msg,
                            "from_scheduled",
                            None,
                        ),
                        "Message_Type_Pinned": getattr(msg, "pinned", None),
                        "Message_Type_Paid_Post": getattr(
                            msg,
                            "paid_suggested_post_stars",
                            None,
                        ),
                        "Message_Type_Paid_Message": getattr(
                            msg,
                            "paid_message_stars",
                            None,
                        ),

                        # Versandinformationen
                        "Message_sent_offline": getattr(msg, "offline", None),
                        "Message_sent_with_Boost": getattr(
                            msg,
                            "from_boosts_applied",
                            None,
                        ),

                        # Statistiken
                        "Count_Forwards": getattr(msg, "forwards", None),

                        "Count_Replies": (
                            msg.replies.replies
                            if getattr(msg, "replies", None) is not None
                            else 0
                        ),

                        # Vollständiges Replies-Objekt wird ebenfalls übernommen und später
                        # durch to_json_safe() konvertiert.
                        "Replies": getattr(msg, "replies", None),

                        "Reply_to_Message": getattr(msg, "reply_to", None),

                        # Chat-Typ
                        "channel_typ_privat": getattr(msg, "is_private", None),
                        "channel_typ_group": getattr(msg, "is_group", None),
                        "channel_typ_channel": getattr(msg, "is_channel", None),

                        "forward": None,
                        "mentions": [],
                        "links": [],
                    }

                    # ==================================================
                    # FORWARD HANDLING
                    # ==================================================
                        

                    fwd_from = msg.fwd_from 

                    if fwd_from is not None:
                        forward_info = handle_forward(
                            fwd_from,
                            depth,
                            discovered,
                        )

                        raw_hit["forward"] = forward_info

                        if (
                            forward_info.get("peer_type")
                            == "PeerChannel"
                        ):
                            forward_id = forward_info.get("id")

                            if forward_id is not None:
                                queue.append(
                                    (
                                        forward_id,
                                        depth + 1,
                                        "forward",
                                    )
                                )

                    # ==================================================
                    # MENTIONS UND LINKS
                    # ==================================================

                    entities = getattr(msg, "entities", None)

                    if entities:
                        mentions = handle_mentions(
                            msg,
                            depth,
                            discovered,
                        )

                        links = handle_links(
                            msg,
                            depth,
                            discovered,
                        )

                        raw_hit["mentions"] = mentions
                        raw_hit["links"] = links

                        # Mention-Namen in die Crawl-Warteschlange aufnehmen.
                        for mention in mentions:
                            username = mention.get("username")

                            if username:
                                queue.append(
                                    (
                                        username,
                                        depth + 1,
                                        "mention",
                                    )
                                )

                        # Telegram-Links in die Crawl-Warteschlange aufnehmen.
                        for link_info in links:
                            url = link_info.get("url", "")

                            if "t.me/" not in url:
                                continue

                            username = url.split("t.me/", 1)[1]
                            username = username.split("?", 1)[0]
                            username = username.split("#", 1)[0]
                            username = username.split("/", 1)[0]
                            username = username.strip().lstrip("@")

                            # Private Einladungslinks und Sonderpfade können
                            # nicht als öffentliche Usernames aufgelöst werden.
                            invalid_names = {
                                "",
                                "joinchat",
                                "share",
                                "addstickers",
                                "proxy",
                                "c",
                                "s",
                            }

                            if (
                                username not in invalid_names
                                and not username.startswith("+")
                            ):
                                queue.append(
                                    (
                                        username,
                                        depth + 1,
                                        "link",
                                    )
                                )

                    # ==================================================
                    # JSON-KONVERTIERUNG UND SPEICHERN
                    # ==================================================

                    hit = to_json_safe(raw_hit)

                    validate_json_data(
                        hit,
                        context=f"message {msg.id}",
                    )

                    # Wichtig: innerhalb der Nachrichtenschleife.
                    results.append(hit)

                    print(
                        f"  Channel: {channel_title}",
                        f"Treffer: Nachricht={msg.id}, "
                        f"Keyword={keyword!r}, "
                        f"Mentions={len(raw_hit.get('mentions', []))}, "
                        f"Links={len(raw_hit.get('links', []))}, "
                        f"Forward={raw_hit.get('forward') is not None}"
                    )

                    save_checkpoints(
                        queue,
                        visited,
                        crawled,
                        discovered,
                        seen,
                        results,
                    )

        # ==================================================
        # OUTPUT
        # ==================================================
        # Dieser Block muss außerhalb von `while queue` stehen.

        checkpoint_path = Path("checkpoint.json")
        temporary_checkpoint_path = Path("checkpoint.json.tmp")

        checkpoint_path.unlink(missing_ok=True)
        temporary_checkpoint_path.unlink(missing_ok=True)

        return [
            to_json_safe(results),
            to_json_safe(crawled),
            to_json_safe(discovered),
        ]