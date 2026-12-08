from telethon.tl.types import (
    MessageEntityMention,
    MessageEntityTextUrl,
    MessageEntityUrl,
    PeerChannel,
    PeerUser,
)

from .serialization import to_json_safe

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
