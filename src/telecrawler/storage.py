"""Utilities for saving crawler results and related metadata."""
from pathlib import Path
from datetime import date
from .config import get_config

def save_results(
    results: list[dict], 
    crawled: dict, 
    discovered: dict, 
    path: Path = None, 
    crawl_name: str = "crawling-results",
) -> None:
    """Save the crawling results and related metadata to files.
    
    Creates the output directory if it does not exist. If no path is provided,
    the results are saved to a dated directory in the user's Downloads folder.

    Args:
        results: Crawling results to save as JSON.
        crawled: Crawled channels with channel information.
        discovered: Discovered channels with channel information.
        path: Output directory. If None, a directory named
            ``{crawl_name}_YYYY-MM-DD`` is created in the user's Downloads
            folder.
        crawl_name: Name prefix for the default results directory.
    """

    if not path:
        path = Path.home() / "Downloads" / Path(crawl_name + "_" + str(date.today()))
    path.mkdir(parents=True, exist_ok=True)
    
    channels = get_config().crawler.channels
    keywords = get_config().crawler.keywords
    crawled_channels = list(crawled.values())
    discovered_channels = list(discovered.values())

    with open(path / "channels.txt", "w", encoding="utf-8") as f:
        for channel in channels:
            f.write(f"{channel}\n")

    with open(path / "keywords.txt", "w", encoding = "utf-8") as f:
        for keyword in keywords:
            f.write(f"{keyword}\n")
    
    import json

    json.dump(results, open(path / "results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(crawled_channels, open(path / "crawled_channels.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(discovered_channels, open(path / "discovered_channels.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
