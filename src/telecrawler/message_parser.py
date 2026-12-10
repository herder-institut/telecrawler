from telethon import utils
from telethon.tl.types import (
    MessageEntityMention,
    MessageEntityTextUrl,
    MessageEntityUrl,
    PeerChannel,
    PeerChat,
    PeerUser,
)

from .serialization import to_json_safe

def handle_forward(msg, depth, discovered) -> dict | None:
    """Extract metadata from a forwarded Telegram message."""

    header = getattr(msg, "fwd_from", None)
    forward = getattr(msg, "forward", None)

    if header is None and forward is not None:
        header = getattr(forward, "original_fwd", None)

    if header is None and forward is None:
        return None

    timestamp = getattr(header, "date", None)
    if timestamp is None:
        timestamp = getattr(forward, "date", None)

    from_id = getattr(header, "from_id", None)
    from_name = getattr(header, "from_name", None)
    
    source_entity = None

    if forward is not None:
        source_entity = (
            getattr(forward, "sender", None)
            or getattr(forward, "chat", None)
        )

    username = getattr(source_entity, "username", None)
    title = getattr(source_entity, "title", None)
    resolved_name = title or from_name or username

    fwd_info = {
        "source_type": "forward",
        "timestamp": (
            timestamp.isoformat()
            if timestamp is not None
            else None
        ),
    }

    if isinstance(from_id, PeerChannel):
        raw_channel_id = from_id.channel_id

        # Wichtig: Die markierte Channel-ID ist z. B. -1001234567890.
        # Eine positive channel_id kann Telethon als User-ID interpretieren.
        marked_channel_id = utils.get_peer_id(from_id)

        # Username ist am zuverlässigsten. Falls keiner vorhanden ist,
        # wird die markierte Telegram-ID verwendet.
        crawl_reference = username or marked_channel_id

        fwd_info.update({
            "id": raw_channel_id,
            "telegram_id": marked_channel_id,
            "username": username,
            "channel_name": resolved_name,
            "peer_type": "PeerChannel",
            "crawl_reference": crawl_reference,
            "depth": depth + 1,
            "source": "forward",
        })

        discovered[str(marked_channel_id)] = dict(fwd_info)
        return fwd_info

    if isinstance(from_id, PeerUser):
        user_id = from_id.user_id

        fwd_info.update({
            "id": user_id,
            "username": username,
            "user_name": from_name or username,
            "peer_type": "PeerUser",
            "depth": depth + 1,
            "source": "forward",
        })

        discovered[str(user_id)] = dict(fwd_info)
        return fwd_info

    if isinstance(from_id, PeerChat):
        chat_id = utils.get_peer_id(from_id)

        fwd_info.update({
            "id": from_id.chat_id,
            "telegram_id": chat_id,
            "channel_name": resolved_name,
            "peer_type": "PeerChat",
            "depth": depth + 1,
            "source": "forward",
        })

        discovered[str(chat_id)] = dict(fwd_info)
        return fwd_info

    # Telegram kann die Quelle aus Datenschutzgründen verbergen.
    if from_id is None:
        name = from_name or resolved_name or "Unknown / hidden forward source"

        fwd_info.update({
            "channel_name": name,
            "channel_type": "private_or_hidden",
            "peer_type": None,
            "depth": depth + 1,
            "source": "forward",
        })

        discovered[name] = dict(fwd_info)
        return fwd_info

    fwd_info.update({
        "peer_type": type(from_id).__name__,
        "from_id": to_json_safe(from_id),
        "channel_name": resolved_name,
        "depth": depth + 1,
        "source": "forward",
    })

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
