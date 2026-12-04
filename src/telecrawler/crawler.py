from telethon import TelegramClient, errors
from telethon.tl.types import PeerChannel, PeerUser
from collections import deque
from .config import get_config
from telethon.tl.types import MessageEntityMention, MessageEntityUrl, MessageEntityTextUrl
from datetime import date
from pathlib import Path
import asyncio
import json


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
    """Extract metadata from a forwarded Telegram message.

    Adds the origin of the forwarded message to the ``discovered`` dictionary
    and returns a dictionary containing the metadata about the forward for the
    current message.

    Args:
        fwd: Forward information from ``msg.fwd_from``.
        depth: Current crawl depth. Discovered forward origins are stored with
            ``depth + 1``.
        discovered: Dictionary of discovered channels and users. The dictionary
            is updated in place.

    Returns:
        A dictionary containing metadata about the forwarded message.
    """
    
    fwd_info = {
        "source_type" : "forward",
        #"timestamp" : fwd.date(date)
    }

    if not fwd.from_id:
        discovered[fwd.from_name] = {
            "channel_name" : fwd.from_name,
            "Channel_Type" : "privat"
        }

        fwd_info.update({
            "channel_name" : fwd.from_name,
            "Channel_Type" : "privat"
        })

    else:
        if isinstance(fwd.from_id, PeerChannel):
            discovered[fwd.from_id.channel_id] = {
                "id": fwd.from_id.channel_id,
                "channel_name": fwd.from_name,
                "Peer_type" : "PeerChannel",
                "depth": depth + 1,
                "source": "forward",
            }

            fwd_info.update({
                "id": fwd.from_id.channel_id,
                "user_name": fwd.from_name,
                "Peer_type" : "PeerChannel",
                "depth": depth + 1,
                "source": "forward"
                })

        elif isinstance(fwd.from_id, PeerUser):
            discovered[fwd.from_id.user_id] = {
                "id": fwd.from_id.user_id,
                "Peer_type" : "PeerUser",
                "user_name": fwd.from_name,
                "depth": depth + 1,
                "source": "forward"
            }

            fwd_info.update({
                "id": fwd.from_id.user_id,
                "user_name": fwd.from_name,
                "Peer_type" : "PeerUser",
                "depth": depth + 1,
                "source": "forward"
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

def save_checkpoints(queue: deque, visited: set, crawled: dict, discovered: dict, seen: set, results, path="checkpoint.json"):
    """Save the current crawler state to a checkpoint file.

    Stores the crawler queue, processed items, discovered channels and users,
    and collected results so that the crawl can be resumed after an 
    interruption.
    
    Args:
        queue: Channels still to be crawled.
        visited: Already visited channel IDs.
        crawled: Successfully crawled channels with channel information.
        discovered: Discovered channels and users.
        seen: Processed message identifiers.
        results: Collected crawling results.
        path: Path to the checkpoint file.
    """

    checkpoint = {
        "queue": list(queue),
        "visited": list(visited),
        "crawled": crawled,
        "discovered": discovered,
        "seen": [list(k) for k in seen],
        "results": results
    }
    
    with open(path, "w", encoding="utf-8") as f:
        json.dump(checkpoint, f, ensure_ascii=False, indent=2)


def load_checkpoint(path="checkpoint.json"):
    """Load and restore a previously saved crawler checkpoint.

    Deserializes the checkpoint file and converts stored values back into the
    data structures used by the crawler.

    Args:
        path: Path to the checkpoint file.

    Returns:
        A tuple containing the restored crawler state
        ``(queue, visited, crawled, discovered, seen, results)``, or ``None`` if
        the checkpoint file does not exist.
    """

    if not Path(path).exists():
        return None
    
    with open(path, encoding="utf-8") as f:
        checkpoint = json.load(f)
    
    queue = deque(tuple(item) for item in checkpoint["queue"])
    visited = set(checkpoint["visited"])
    crawled = {int(k): v for k, v in checkpoint["crawled"].items()}
    discovered = checkpoint["discovered"]  
    seen = {tuple(item) for item in checkpoint["seen"]}
    results = checkpoint["results"]
    
    return queue, visited, crawled, discovered, seen, results


async def crawl(max_depth) -> list:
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

            except errors.ChannelInvalidError as g:
                print(f"Error with {channel}: {g}, Channel not found")
            
            except errors.FloodWaitError as e:
                print(f"Fehler bei {channel}: {e}")
                await asyncio.sleep(e.seconds)
                
            except errors.ChannelPrivateError:
                print(f"Private channel, skipping: {channel}")
                discovered[channel] = {
                    "channel_name": channel,
                    "Channel_Type": "privat",
                }
                continue
            except KeyboardInterrupt:
                print("Interrupted — saving checkpoint...")
                save_checkpoints(queue, visited, crawled, discovered, seen, results)
                raise

            visited.add(entity.id)

            crawled[entity.id] = {
                "id": entity.id,
                "channel_name" : entity.title,
                "username": entity.username,
                # "channel_typ_privat" : is_private,
                # "channel_typ_group" : is_group,
                # "channel_typ_channel" : is_channel,
                "depth": depth,
                "source": source
            }
            
            print(f"Crawl: {entity.title} (Depth={depth})")

            for keyword in keywords:

                async for msg in client.iter_messages(entity, search=keyword):

                    key = (msg.chat_id, msg.id)
                    if key in seen:
                        continue
                    seen.add(key)

                    hit = {
                        "Channel_ID": msg.chat_id,
                        "Channel_Name" : entity.title,
                        "Keyword": keyword,
                        "Message_ID": msg.id,
                        "Message" : msg.message,
                        #"Emoji_Reaction" : msg.reactions,  # TypeError: Object of type MessageReactions is not JSON serializable
                        #"Reactions_possible" : msg.reactions_are_possible,
                        #"Message_from" : msg.from_id,
                        #"Message_Author" : msg.post_author, 
                        #"Message_Date" : date.isoformat(msg.date),
                        #"Message_Date_edit" : date.isoformat(msg.edit_date) if msg.edit_date is not None else None,
                        #"Message_Edit_hide" : msg.edit_hide,
                        #"Message_grouped_ID" : msg.grouped_id,
                        #"Media" : msg.media,  # TypeError: Object of type MessageMediaPhoto is not JSON serializable
                        #"Photo" : msg.photo,  # TypeError: Object of type Photo is not JSON serializable
                        #"Document" : msg.document,
                        #"Audio" : msg.audio, 
                        #"Video" : msg.video, 
                        #"Gif" : msg.gif,
                        #"Sticker" : msg.sticker,
                        #"Message_Type_Post" : msg.post,
                        #"Message_Type_Suggested_Post" : msg.suggested_post,
                        #"Message_Type_Legacy" : msg.legacy,
                        #"Message_Type_via_Bot" : msg.via_bot_id,
                        #"Message_Type_via_Business_Bot" : msg.via_business_bot_id,
                        #"Message_Type_Restriction" : msg.restriction_reason,
                        #"Message_Type_Scheduled_Message" : msg.from_scheduled,
                        #"Message_Type_Pinned" : msg.pinned,
                        #"Message_Type_Paid_Post" : msg.paid_suggested_post_stars,                            
                        #"Message_Type_Paid_Message" : msg.paid_message_stars,
                        #"Message_sent_offline" : msg.offline,
                        #"Message_sent_with_Boost" : msg.from_boosts_applied,
                        #"Count_Views" : msg.view,  # AttributeError: 'Message' object has no attribute 'view'
                        #"Count_Forwards" : msg.forwards,
                        #"Count_Replies" : msg.replies,
                        #"Reply_to_Message" : msg.reply_to,
                        "channel_typ_privat" : msg.is_private,
                        "channel_typ_group" : msg.is_group,
                        "channel_typ_channel" : msg.is_channel,                  
                    }
    
                

                    # ==================================================
                    # FORWARD HANDLING
                    # ==================================================
                        
                    if msg.fwd_from:
                            hit["forward"] = handle_forward(msg.fwd_from, depth, discovered)
                            if hit["forward"].get("Peer_type") == "PeerChannel":
                                queue.append((hit["forward"]["id"], depth+1, "forward"))
                        
                    if msg.entities:
                        hit["mentions"] = handle_mentions(msg, depth, discovered)
                        hit["links"] = handle_links(msg, depth, discovered)
                        
                        for mention in hit["mentions"]:
                            queue.append((mention["username"], depth+1, "mention"))

                        for link in hit["links"]:
                            if "t.me" in link["url"]:
                                username = link["url"].split("t.me/")[1]
                                queue.append((username, depth+1, "link"))

                    # ==================================================
                    # LINKS + MENTIONS
                    # ==================================================
                    # if len(visited) % 1 == 0:  # Anpassung nach mehr Erfahrung, nach jedem Channel speichern
                  

                    
                    
                    results.append(hit)

                    save_checkpoints(queue, visited, crawled, discovered, seen, results)

            
        # ==================================================
        # OUTPUT
        # ==================================================

        if Path("checkpoint.json").exists():
            Path("checkpoint.json").unlink()

        return [results, crawled, discovered]

