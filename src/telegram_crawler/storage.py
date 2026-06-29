from pathlib import Path
from datetime import date
from .config import get_config

def save_results(results: list[dict], crawled: dict, discovered: dict, path: str = None, crawl_name: str = "crawling-results") -> None:
    """"Save the results of the Telegram search to a file in JSON format and a specified path."""

    if not path:
        path = Path.home() / "Downloads" / Path(crawl_name + "_" + str(date.today()))
    path.mkdir(parents=True, exist_ok=True)
    
    channels = get_config().crawler.channels
    keywords = get_config().crawler.keywords
    crawled_channels = list(crawled.values())
    discoverd_channels = list(discovered.values())

    with open(path / "channels.txt", "w", encoding="utf-8") as f:
        for channel in channels:
            f.write(f"{channel}\n")

    with open(path / "keywords.txt", "w", encoding = "utf-8") as f:
        for keyword in keywords:
            f.write(f"{keyword}\n")
    
    import json

    json.dump(results, open(path / "results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(crawled_channels, open(path / "crawled_channels.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(discoverd_channels, open(path / "discovered_channels.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
