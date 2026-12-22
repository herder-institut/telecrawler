import asyncio
import threading

from collections import deque
from pathlib import Path
from collections.abc import Callable
from typing import Any

from telethon import TelegramClient, errors

from .checkpoint import (
    load_checkpoint,
    save_checkpoints,
)
from .config import get_config
from .message_parser import (
    handle_forward,
    handle_links,
    handle_mentions,
)
from .serialization import (
    to_json_safe,
    validate_json_data,
)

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

def normalize_channel_reference(channel: str | int) -> tuple[str, str | int]:
    """Create a stable key for queue duplicate detection."""

    if isinstance(channel, int):
        return ("id", channel)

    normalized = channel.strip().lstrip("@").lower()
    return ("username", normalized)

def enqueue_channel(
    queue: deque,
    scheduled: set,
    channel: str | int,
    depth: int,
    source: str,
) -> bool:
    """Add a channel only if it has not already been scheduled."""

    key = normalize_channel_reference(channel)

    if key in scheduled:
        return False

    scheduled.add(key)
    queue.append((channel, depth, source))
    return True


async def crawl(max_depth: int,
                resume: bool = False,
                on_event = None, 
                stop_event = None,
                checkpoint_path: str | Path = "checkpoint.json",
                session_path: str | Path = "session",
                ) -> list:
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

    checkpoint_path = Path(checkpoint_path)
    session_path = str(session_path)

    def emit(event_type: str, **payload) -> None:
        if on_event is not None:
            on_event({"type": event_type, **payload})

    def log(message: str) -> None:
        print(message)
        emit("log", message=message)

    def cleanup(path : Path) -> None:
        pattern = f".{path.name}.*.tmp"

        for temp_file in path.parent.glob(pattern):
            try:
                temp_file.unlink(missing_ok=True)
            except OSError:
                pass

    def should_stop() -> bool:
        return stop_event is not None and stop_event.is_set()


    config = get_config()
    channels = set(config.crawler.channels)
    keywords = set(config.crawler.keywords)
    
    api_id = config.telegram.api_id
    api_hash = config.telegram.api_hash

    async with TelegramClient(str(session_path), api_id, api_hash) as client:

        checkpoint_path = Path(checkpoint_path)
        temporary_checkpoint_path = Path("checkpoint.json.tmp")
        cleanup(checkpoint_path)

        if not resume:
            checkpoint_path.unlink(missing_ok=True)
            checkpoint = None
        else:
            checkpoint = load_checkpoint(checkpoint_path)
        
        if checkpoint:
            queue, visited, crawled, discovered, seen, results = checkpoint

            scheduled = {
                normalize_channel_reference(channel)
                for channel, _depth, _source in queue
            }

            for entity_id, channel_info in crawled.items():
                scheduled.add(normalize_channel_reference(entity_id))

                username = channel_info.get("username")

                if username:
                    scheduled.add(normalize_channel_reference(username))

            print("Resuming from checkpoint...")
        else:
            queue = deque()
            scheduled = set()

            results = []
            seen = set()
            visited = set()
            crawled = {}
            discovered = {}

            for channel in channels:
                enqueue_channel(
                queue,
                scheduled,
                channel,
                depth=0,
                source="seed",
            )

        stopped = False

        while queue:

            if should_stop():
                stopped = True
                break

            channel, depth, source = queue.popleft()

            if depth > max_depth:
                continue

            if should_stop():
                stopped = True
                break
            
            try:
                entity = await client.get_entity(channel)

                scheduled.add(
                    normalize_channel_reference(entity.id)
                )

                entity_username = getattr(entity, "username", None)

                if entity_username:
                    scheduled.add(
                        normalize_channel_reference(entity_username)
                    )

                if entity.id in visited:
                    continue

            except (
                errors.ChannelInvalidError,
                errors.UsernameInvalidError,
                errors.UsernameNotOccupiedError,
            ) as exc:
                print(f"No channel or invalid channel: {channel}: {exc}")
                continue

            except errors.FloodWaitError as exc:
                print(
                    f"Flood-Wait {channel}: "
                    f"{exc.seconds} Seconds"
                )
                remaining = exc.seconds
                while remaining > 0 and not should_stop():
                    await asyncio.sleep(min(1, remaining))
                    remaining -= 1

                if should_stop():
                    stopped = True
                    break

                # Channel to queue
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
                print(f"Private Channel, will be skipped: {channel}")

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
                    if should_stop():
                        stopped = True
                        break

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

                        # Reactions
                        "Reactions": getattr(msg, "reactions", None),
                        "Reactions_possible": getattr(
                            msg,
                        "reactions_are_possible",
                        None,
                        ),

                        # Sender
                        "Message_from": getattr(msg, "from_id", None),
                        "Message_Author": getattr(msg, "post_author", None),

                        # Date
                        "Message_Date": getattr(msg, "date", None),
                        "Message_Date_edit": getattr(msg, "edit_date", None),

                        "Message_Edit_hide": getattr(msg, "edit_hide", None),
                        "Message_grouped_ID": getattr(msg, "grouped_id", None),

                        # Media
                        "Media": getattr(msg, "media", None),
                        "Photo": getattr(msg, "photo", None),
                        "Document": getattr(msg, "document", None),
                        "Audio": getattr(msg, "audio", None),
                        "Video": getattr(msg, "video", None),
                        "Gif": getattr(msg, "gif", None),
                        "Sticker": getattr(msg, "sticker", None),

                        # Message Types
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

                        # Message Informations
                        "Message_sent_offline": getattr(msg, "offline", None),
                        "Message_sent_with_Boost": getattr(
                            msg,
                            "from_boosts_applied",
                            None,
                        ),

                        # Stats
                        "Count_Forwards": getattr(msg, "forwards", None),

                        "Count_Replies": (
                            msg.replies.replies
                            if getattr(msg, "replies", None) is not None
                            else 0
                        ),
                        
                        "Replies": getattr(msg, "replies", None),

                        "Reply_to_Message": getattr(msg, "reply_to", None),

                        # Chat Type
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

                    forward_info = handle_forward(
                            msg,
                            depth,
                            discovered,
                        )

                    if forward_info is not None:
                        raw_hit["forward"] = forward_info

                        if forward_info.get("peer_type") == "PeerChannel":
                            crawl_reference = forward_info.get("crawl_reference")

                            if crawl_reference is not None:
                                enqueue_channel(
                                    queue,
                                    scheduled,
                                    crawl_reference,
                                    depth + 1,
                                    "forward",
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
                                enqueue_channel(
                                    queue,
                                    scheduled,
                                    username,
                                    depth + 1,
                                    "mention",
                                )

                        for link_info in links:
                            url = link_info.get("url", "")

                            if "t.me/" not in url:
                                continue

                            username = url.split("t.me/", 1)[1]
                            username = username.split("?", 1)[0]
                            username = username.split("#", 1)[0]
                            username = username.split("/", 1)[0]
                            username = username.strip().lstrip("@")

                            # Privat Links cant be used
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
                                enqueue_channel(
                                    queue,
                                    scheduled,
                                    username,
                                    depth + 1,
                                    "link",
                                )

                    # ==================================================
                    # JSON and Safe
                    # ==================================================

                    hit = to_json_safe(raw_hit)

                    validate_json_data(
                        hit,
                        context=f"message {msg.id}",
                    )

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
                        path=checkpoint_path
                    )

        # ==================================================
        # OUTPUT
        # ==================================================

        if stopped: 
            save_checkpoints(
                queue,
                visited,
                crawled,
                discovered,
                seen,
                results,
                path = checkpoint_path,
            )

            emit(
                "stopped",
                results=len(results),
                crawled=len(crawled),
                discovered=len(discovered),
            )
        else:
            checkpoint_path.unlink(missing_ok=True)

        cleanup(checkpoint_path)

        return [
            to_json_safe(results),
            to_json_safe(crawled),
            to_json_safe(discovered),
        ]