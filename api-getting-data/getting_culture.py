import csv
import json
import re
import time

import requests
from rich.console import Console
from rich.table import Table

console = Console()

HEADERS = {
    "User-Agent": "is310-course/1.0 (https://itz-cici27.github.io; cicizhu2@illinois.edu)"
}

WIKI_API_URL = "https://en.wikipedia.org/w/api.php"
MUSICBRAINZ_URL = "https://musicbrainz.org/ws/2"
MUSICBRAINZ_DELAY = 1.1  # seconds to wait after every MusicBrainz call

WIKI_CATEGORY = "Category:K-pop music groups"

GROUPS_TO_CONNECT = [
    "BTS",
    "Blackpink",
    "Twice (group)",
    "NewJeans",
    "Stray Kids",
    "Seventeen (South Korean band)",
]

# How many MusicBrainz search results to check when looking for a match
CANDIDATES_TO_CHECK = 3

MUSICBRAINZ_FILE = "musicbrainz_kpop_artists.json"
CONNECTIONS_FILE = "musicbrainz_wikipedia_kpop_connections.csv"

# Shared request helper

def get_json(url, params, retries=2, retry_wait=3):
    """
    Make a GET request and return parsed JSON, or None if anything goes wrong.
    A 503 usually means "slow down," so we wait and try again a couple of times.
    """
    try:
        response = requests.get(url, params=params, headers=HEADERS, timeout=15)
    except requests.RequestException as error:
        console.print(f"[red]Request failed:[/red] {error}")
        return None

    if response.status_code == 503 and retries > 0:
        console.print(f"[yellow]Got 503, waiting {retry_wait} seconds and retrying...[/yellow]")
        time.sleep(retry_wait)
        return get_json(url, params, retries - 1, retry_wait * 2)

    if response.status_code != 200:
        console.print(f"[red]Got status {response.status_code} from {response.url}[/red]")
        return None

    try:
        return response.json()
    except ValueError:
        console.print(f"[red]Response from {response.url} was not JSON[/red]")
        return None


def musicbrainz_get(path, params):
    """Call MusicBrainz in JSON format, then pause to respect the rate limit."""
    params = {**params, "fmt": "json"}
    data = get_json(f"{MUSICBRAINZ_URL}/{path}", params)
    time.sleep(MUSICBRAINZ_DELAY)
    return data

# Part 1: Wikipedia (MediaWiki Action API)

def get_wiki_category_members(category, limit=50):
    """Return the titles of article pages in a Wikipedia category."""
    data = get_json(WIKI_API_URL, {
        "action": "query",
        "list": "categorymembers",
        "cmtitle": category,
        "cmtype": "page",
        "cmlimit": limit,
        "format": "json",
        "formatversion": 2,
    })
    if data is None or "query" not in data:
        return []
    return [page["title"] for page in data["query"]["categorymembers"]]


def get_wiki_page_info(title):
    """Get the Wikidata ID and language links for one Wikipedia article."""
    data = get_json(WIKI_API_URL, {
        "action": "query",
        "titles": title,
        "prop": "langlinks|pageprops",
        "ppprop": "wikibase_item",
        "lllimit": "max",
        "redirects": 1,
        "format": "json",
        "formatversion": 2,
    })
    if data is None or "query" not in data:
        return None

    page = data["query"]["pages"][0]
    if page.get("missing"):
        return None

    langlinks = page.get("langlinks", [])
    korean_title = ""
    for link in langlinks:
        if link.get("lang") == "ko":
            korean_title = link.get("title", "")

    return {
        "title": page["title"],
        "wikidata_id": page.get("pageprops", {}).get("wikibase_item", ""),
        "language_link_count": len(langlinks),
        "languages": [link.get("lang") for link in langlinks],
        "korean_title": korean_title,
    }

# Part 2: MusicBrainz API

def search_musicbrainz_artists(query, limit=10):
    """
    Search MusicBrainz artists with a Lucene-style query.
    Returns a list of artists (possibly empty), or None if the request failed.
    """
    data = musicbrainz_get("artist", {"query": query, "limit": limit})
    if data is None:
        return None
    return data.get("artists", [])


def get_musicbrainz_wikidata_id(mbid):
    """
    Look up one artist and return the Wikidata ID MusicBrainz links to.
    Returns "" if the artist has no Wikidata link, or None if the request failed.
    """
    data = musicbrainz_get(f"artist/{mbid}", {"inc": "url-rels"})
    if data is None:
        return None
    for relation in data.get("relations", []):
        if relation.get("type") == "wikidata":
            resource = relation.get("url", {}).get("resource", "")
            return resource.rstrip("/").split("/")[-1]
    return ""


def simplify_artist(artist):
    """Keep only the item data we care about from a MusicBrainz artist record."""
    korean_aliases = [
        alias.get("name")
        for alias in artist.get("aliases", [])
        if alias.get("locale") == "ko"
    ]
    return {
        "musicbrainz_id": artist.get("id", ""),
        "name": artist.get("name", ""),
        "sort_name": artist.get("sort-name", ""),
        "type": artist.get("type", ""),
        "country": artist.get("country", ""),
        "disambiguation": artist.get("disambiguation", ""),
        "korean_aliases": korean_aliases,
        "tags": [tag.get("name") for tag in artist.get("tags", [])],
    }

# Part 3: Connecting the two

def connect_group(wiki_title):
    """
    Start from a Wikipedia article, search for the same group on MusicBrainz,
    and check whether both sources point to the same Wikidata item.
    Returns (row for the CSV, matched MusicBrainz artist or None).
    """
    row = {
        "wikipedia_title": wiki_title,
        "wikidata_id": "",
        "language_link_count": "",
        "korean_wikipedia_title": "",
        "musicbrainz_search_name": "",
        "musicbrainz_results": 0,
        "matched_result_rank": "",
        "musicbrainz_name": "",
        "musicbrainz_id": "",
        "musicbrainz_country": "",
        "musicbrainz_korean_aliases": "",
        "match_status": "",
    }

    wiki = get_wiki_page_info(wiki_title)
    if wiki is None:
        row["match_status"] = "not found on Wikipedia"
        return row, None

    row["wikipedia_title"] = wiki["title"]
    row["wikidata_id"] = wiki["wikidata_id"]
    row["language_link_count"] = wiki["language_link_count"]
    row["korean_wikipedia_title"] = wiki["korean_title"]

    # Wikipedia titles like "Twice (group)" need the parenthetical removed
    # before searching MusicBrainz, which stores the plain group name.
    search_name = re.sub(r"\s*\(.*\)$", "", wiki["title"])
    row["musicbrainz_search_name"] = search_name

    search_limit = 10
    candidates = search_musicbrainz_artists(f'artist:"{search_name}"', limit=search_limit)
    if candidates is None:
        row["match_status"] = "MusicBrainz request failed (try rerunning)"
        return row, None

    # "10+" means the search hit our limit, so there may be many more matches
    count = len(candidates)
    row["musicbrainz_results"] = f"{count}+" if count == search_limit else count
    if not candidates:
        row["match_status"] = "not found on MusicBrainz"
        return row, None

    if not wiki["wikidata_id"]:
        # Nothing to compare against, so fall back to the top search result
        top = candidates[0]
        row["matched_result_rank"] = 1
        row["musicbrainz_name"] = top.get("name", "")
        row["musicbrainz_id"] = top.get("id", "")
        row["match_status"] = "unconfirmed (Wikipedia page has no Wikidata ID)"
        return row, top

    # Check the top few results until one links to the same Wikidata item
    failed_lookups = 0
    for rank, candidate in enumerate(candidates[:CANDIDATES_TO_CHECK], start=1):
        mb_wikidata_id = get_musicbrainz_wikidata_id(candidate.get("id", ""))
        if mb_wikidata_id is None:
            failed_lookups += 1
            continue
        if mb_wikidata_id == wiki["wikidata_id"]:
            simplified = simplify_artist(candidate)
            row["matched_result_rank"] = rank
            row["musicbrainz_name"] = simplified["name"]
            row["musicbrainz_id"] = simplified["musicbrainz_id"]
            row["musicbrainz_country"] = simplified["country"]
            row["musicbrainz_korean_aliases"] = "; ".join(simplified["korean_aliases"])
            row["match_status"] = "confirmed (same Wikidata ID)"
            return row, candidate

    row["match_status"] = (
        f"no confirmed match in top {CANDIDATES_TO_CHECK} of {row['musicbrainz_results']} results"
    )
    if failed_lookups:
        row["match_status"] += f" ({failed_lookups} lookup(s) failed, try rerunning)"
    return row, None

# Main

def main():
    console.rule("Part 1: Wikipedia (MediaWiki Action API)")
    members = get_wiki_category_members(WIKI_CATEGORY)
    console.print(f"Got {len(members)} pages from {WIKI_CATEGORY}:")
    console.print(members)

    console.rule("Part 2: MusicBrainz API")
    raw_artists = search_musicbrainz_artists('tag:"k-pop" AND type:group', limit=25)
    if raw_artists is None:
        console.print("[red]The MusicBrainz tag search failed, so Part 2 is empty this run.[/red]")
        raw_artists = []
    tagged_artists = [simplify_artist(artist) for artist in raw_artists]

    table = Table(title='MusicBrainz groups tagged "k-pop"')
    table.add_column("Name")
    table.add_column("Country")
    table.add_column("Korean alias")
    table.add_column("Disambiguation")
    for artist in tagged_artists:
        table.add_row(
            artist["name"],
            artist["country"],
            ", ".join(artist["korean_aliases"]),
            artist["disambiguation"],
        )
    console.print(table)

    console.rule("Part 3: Connecting Wikipedia and MusicBrainz")
    console.print("Looking up each group (MusicBrainz is slow on purpose, hang tight)...")

    rows = []
    matched_artists = []
    for title in GROUPS_TO_CONNECT:
        try:
            row, artist = connect_group(title)
        except Exception as error:  # one bad lookup should not crash the script
            console.print(f"[red]Something went wrong with {title}: {error}[/red]")
            row = {"wikipedia_title": title, "match_status": f"error: {error}"}
            artist = None
        rows.append(row)
        if artist is not None:
            matched_artists.append(simplify_artist(artist))
        console.print(f"  {title}: {row['match_status']}")

    results = Table(title="Wikipedia vs. MusicBrainz")
    results.add_column("Wikipedia title")
    results.add_column("Language links")
    results.add_column("Korean Wikipedia title")
    results.add_column("MB results")
    results.add_column("Match rank")
    results.add_column("Status")
    for row in rows:
        results.add_row(
            str(row.get("wikipedia_title", "")),
            str(row.get("language_link_count", "")),
            str(row.get("korean_wikipedia_title", "")),
            str(row.get("musicbrainz_results", "")),
            str(row.get("matched_result_rank", "")),
            str(row.get("match_status", "")),
        )
    console.print(results)

    all_artists = {}
    for artist in tagged_artists + matched_artists:
        all_artists[artist["musicbrainz_id"]] = artist  # removes duplicates

    with open(MUSICBRAINZ_FILE, "w", encoding="utf-8") as file:
        json.dump(list(all_artists.values()), file, ensure_ascii=False, indent=2)

    fieldnames = [
        "wikipedia_title", "wikidata_id", "language_link_count",
        "korean_wikipedia_title", "musicbrainz_search_name",
        "musicbrainz_results", "matched_result_rank", "musicbrainz_name",
        "musicbrainz_id", "musicbrainz_country",
        "musicbrainz_korean_aliases", "match_status",
    ]
    with open(CONNECTIONS_FILE, "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames, restval="")
        writer.writeheader()
        writer.writerows(rows)

    console.print(f"\nSaved {len(all_artists)} MusicBrainz artists to {MUSICBRAINZ_FILE}")
    console.print(f"Saved {len(rows)} connection rows to {CONNECTIONS_FILE}")


if __name__ == "__main__":
    main()