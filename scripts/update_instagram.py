import html
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
MEDIA_URL = "https://graph.instagram.com/v27.0/me/media"
MEDIA_FIELDS = "id,permalink"
POSTS_LIMIT = 3


class InstagramUpdateError(Exception):
    pass


def parse_media_response(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise InstagramUpdateError("Instagram API response does not contain a media list.")

    posts = []
    for item in payload["data"][:POSTS_LIMIT]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
            raise InstagramUpdateError("Instagram API returned a media item without an ID.")
        permalink = item.get("permalink")
        if not isinstance(permalink, str):
            raise InstagramUpdateError("Instagram API returned a media item without a permalink.")
        try:
            parsed_url = urlsplit(permalink)
        except ValueError as error:
            raise InstagramUpdateError("Instagram API returned an invalid permalink.") from error
        if parsed_url.scheme != "https" or parsed_url.hostname not in {"instagram.com", "www.instagram.com"}:
            raise InstagramUpdateError("Instagram API returned a permalink outside instagram.com.")
        posts.append(permalink)

    if not posts:
        raise InstagramUpdateError("Instagram API returned no posts; existing embeds were left unchanged.")
    return posts


def fetch_instagram_posts(access_token):
    query = urlencode({"fields": MEDIA_FIELDS, "limit": POSTS_LIMIT})
    request = Request(
        f"{MEDIA_URL}?{query}",
        headers={
            "Authorization": f"Bearer {access_token}",
            "User-Agent": "Marlboro-Holmdel-Instagram-Updater/1.0",
        },
    )
    try:
        with urlopen(request, timeout=30) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            payload = json.loads(response.read().decode(charset))
    except HTTPError as error:
        raise InstagramUpdateError(f"Instagram API returned HTTP {error.code}.") from error
    except (URLError, TimeoutError) as error:
        raise InstagramUpdateError("Could not connect to the Instagram API.") from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise InstagramUpdateError("Instagram API returned invalid JSON.") from error
    return parse_media_response(payload)


def render_post(permalink):
    safe_url = html.escape(permalink, quote=True)
    label = "View team post on Instagram"
    return (
        '          <div class="instagram-embed">\n'
        f'            <blockquote class="instagram-media" data-instgrm-permalink="{safe_url}" data-instgrm-version="14">\n'
        f'              <a href="{safe_url}" target="_blank" rel="noopener noreferrer">{label}</a>\n'
        "            </blockquote>\n"
        f'            <a class="instagram-fallback" href="{safe_url}" target="_blank" rel="noopener noreferrer">{label}</a>\n'
        "          </div>"
    )


def update_homepage(source, posts):
    marker = re.compile(
        r"(<!-- AUTO-INSTAGRAM-START -->)(.*?)(<!-- AUTO-INSTAGRAM-END -->)",
        re.DOTALL,
    )
    matches = list(marker.finditer(source))
    if len(matches) != 1:
        raise InstagramUpdateError("Could not find exactly one automatic Instagram section in index.html.")
    content = "\n" + "\n".join(render_post(post) for post in posts) + "\n          "
    match = matches[0]
    return source[:match.start()] + match.group(1) + content + match.group(3) + source[match.end():]


def main():
    access_token = os.environ.get("INSTAGRAM_ACCESS_TOKEN", "").strip()
    if not access_token:
        print("Instagram refresh skipped: add the INSTAGRAM_ACCESS_TOKEN Actions secret.")
        return

    index_path = ROOT / "index.html"
    try:
        source = index_path.read_text(encoding="utf-8")
    except OSError as error:
        raise InstagramUpdateError(f"Could not read index.html: {error}") from error

    posts = fetch_instagram_posts(access_token)
    updated = update_homepage(source, posts)
    if updated == source:
        print("Instagram posts are already up to date.")
        return

    try:
        index_path.write_text(updated, encoding="utf-8")
    except OSError as error:
        raise InstagramUpdateError(f"Could not update index.html: {error}") from error
    print(f"Updated the homepage with {len(posts)} recent Instagram posts.")


if __name__ == "__main__":
    try:
        main()
    except InstagramUpdateError as error:
        print(f"Instagram refresh failed: {error}", file=sys.stderr)
        sys.exit(1)
