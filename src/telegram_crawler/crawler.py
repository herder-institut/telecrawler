from telethon import TelegramClient, errors
from telethon.tl.types import PeerChannel, PeerUser
from collections import deque
import json
from .config import get_config
from telethon.tl.types import MessageEntityMention, MessageEntityUrl, MessageEntityTextUrl

MAX_DEPTH = 2


async def login():
    """Login to Telegram using the configured API credentials."""
    config = get_config()
    api_id = config.telegram.api_id
    api_hash = config.telegram.api_hash

    async with TelegramClient("session", api_id, api_hash):
        pass


async def logout():
    """Logout from Telegram and delete the session file."""
    config = get_config()
    api_id = config.telegram.api_id
    api_hash = config.telegram.api_hash

    async with TelegramClient("session", api_id, api_hash) as client:
        await client.log_out()


def handle_forward(fwd, depth, discovered):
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


def handle_mentions(msg, depth, discovered):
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


def handle_links(msg, depth, discovered):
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


async def search():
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
            if depth > MAX_DEPTH:
                continue

            try:

                entity = await client.get_entity(channel)
                if entity.id in visited:
                    continue   

                visited.add(entity.id)

                crawled[entity.id] = {
                    "id": entity.id,
                    "channel_name" : entity.title,
                    "username": entity.username,
                    "depth": depth,
                    "source": source
                }

                print(f"Crawle: {entity.title} (Depth={depth})")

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
                            "Message" : msg.message
                        }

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

            except errors.FloodWaitError as e:
                print(f"Fehler bei {channel}: {e}")
                #await asyncio.sleep(e.seconds)

        # ==================================================
        # OUTPUT
        # ==================================================
        json.dump(results, open("results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        json.dump(list(crawled.values()), open("crawled_channels.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        json.dump(list(discovered.values()), open("discovered_channels.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)



#########
# 1. Funktion soll nur überprüfen ob keyword in chats
# 2. funktionen sollen weiter funktionalität bereitstellen 
    # überprüfung forwads, mentions, links in eigene funktionen kapseln
    # get_channel names funktion für forwards, etc.
# 3. Floodwait übergeben an await funktion
# 4. properties der einzelnen objekte anschauem
# 5. fortsetzbare crawls