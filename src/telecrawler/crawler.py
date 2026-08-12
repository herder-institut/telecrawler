from telethon import TelegramClient, errors
from telethon.tl.types import PeerChannel, PeerUser
from collections import deque
from .config import get_config
from telethon.tl.types import MessageEntityMention, MessageEntityUrl, MessageEntityTextUrl
from datetime import date
import asyncio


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


async def crawl(max_depth) -> list:
    """Search Telegram channels based on the configuration."""

    config = get_config()
    channels = set(config.crawler.channels)
    keywords = set(config.crawler.keywords)
    
    api_id = config.telegram.api_id
    api_hash = config.telegram.api_hash

    async with TelegramClient("session", api_id, api_hash) as client:

        queue = deque((c, 0, "seed") for c in channels)

        results = []
        seen = set()
        visited = set()
        crawled = {}
        discovered = {}

        while queue:

            channel, depth, source = queue.popleft()
            if depth > max_depth:
                continue

            try:

                entity = await client.get_entity(channel)
                if entity.id in visited:
                    continue

            except errors.FloodWaitError as e:
                print(f"Error with {channel}: {e}, too many requests")
                await asyncio.sleep(e.seconds)

            except errors.ChannelPrivateError as f:
                print(f"Error with {channel}: {f}, privat Channel")
            
            except errors.ChannelInvalidError as g:
                print(f"Error with {channel}: {g}, Channel not found")   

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
                        "Reactions_possible" : msg.reactions_are_possible,
                        "Message_from" : msg.from_id,
                        "Message_Author" : msg.post_author, 
                        "Message_Date" : date.isoformat(msg.date),
                        "Message_Date_edit" : date.isoformat(msg.edit_date) if msg.edit_date is not None else None,
                        "Message_Edit_hide" : msg.edit_hide,
                        "Message_grouped_ID" : msg.grouped_id,
                        #"Media" : msg.media,  # TypeError: Object of type MessageMediaPhoto is not JSON serializable
                        #"Photo" : msg.photo,  # TypeError: Object of type Photo is not JSON serializable
                        "Document" : msg.document,
                        "Audio" : msg.audio, 
                        "Video" : msg.video, 
                        "Gif" : msg.gif,
                        "Sticker" : msg.sticker,
                        "Message_Type_Post" : msg.post,
                        "Message_Type_Suggested_Post" : msg.suggested_post,
                        "Message_Type_Legacy" : msg.legacy,
                        "Message_Type_via_Bot" : msg.via_bot_id,
                        "Message_Type_via_Business_Bot" : msg.via_business_bot_id,
                        "Message_Type_Restriction" : msg.restriction_reason,
                        "Message_Type_Scheduled_Message" : msg.from_scheduled,
                        "Message_Type_Pinned" : msg.pinned,
                        "Message_Type_Paid_Post" : msg.paid_suggested_post_stars,                            
                        "Message_Type_Paid_Message" : msg.paid_message_stars,
                        "Message_sent_offline" : msg.offline,
                        "Message_sent_with_Boost" : msg.from_boosts_applied,
                        #"Count_Views" : msg.view,  # AttributeError: 'Message' object has no attribute 'view'
                        "Count_Forwards" : msg.forwards,
                        "Count_Replies" : msg.replies,
                        "Reply_to_Message" : msg.reply_to,
                        
                        "channel_typ_privat" : msg.is_private,
                        "channel_typ_group" : msg.is_group,
                        "channel_typ_channel" : msg.is_channel,                  
                    }
                    # Media zu ja/nein has_media
                    # geo mit peer_id
                

                    # ==================================================
                    # FORWARD HANDLING
                    # ==================================================
                        
                    if msg.fwd_from:
                        hit["forward"] = handle_forward(msg.fwd_from, depth, discovered)
                    
                    if msg.entities:
                        hit["mentions"] = handle_mentions(msg, depth, discovered)
                        hit["links"] = handle_links(msg, depth, discovered)

                    # ==================================================
                    # LINKS + MENTIONS
                    # ==================================================
                    
                    results.append(hit)

            
        # ==================================================
        # OUTPUT
        # ==================================================
        return [results, crawled, discovered]


#########
# 1. Funktion soll nur überprüfen ob keyword in chats
# 2. funktionen sollen weiter funktionalität bereitstellen 
    # überprüfung forwads, mentions, links in eigene funktionen kapseln
    # get_channel names funktion für forwards, etc.
# 3. Floodwait übergeben an await funktion
# 4. properties der einzelnen objekte anschauem
# 5. fortsetzbare crawls