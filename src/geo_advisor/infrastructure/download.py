import shutil
import urllib.request
from pathlib import Path


def download_once(url: str, target: Path) -> None:
    """Downloads unless the file is already there. Delete the file to get fresh data."""
    if target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    # A temporary name first, so a broken download is never mistaken for data.
    partial = target.with_suffix(".part")
    request = urllib.request.Request(url, headers={"User-Agent": "geo-advisor"})
    with urllib.request.urlopen(request, timeout=60) as response, partial.open("wb") as file:
        shutil.copyfileobj(response, file)
    partial.replace(target)
