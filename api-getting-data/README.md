# GETting Culture Across APIs: K-pop on Wikipedia and MusicBrainz

For this assignment I compared two APIs that both describe K-pop groups: Wikipedia's MediaWiki Action API and the MusicBrainz API. I picked K-pop because it's something I'm actually into, and I wanted to see how two different communities document the same groups.

## What the script does

`getting_culture.py` has three parts:

1. **Wikipedia:** gets the list of pages in Wikipedia's "K-pop music groups" category.
2. **MusicBrainz:** searches for groups tagged "k-pop" and prints their names, countries, and Korean aliases.
3. **Connecting the two:** for six groups (BTS, Blackpink, Twice, NewJeans, Stray Kids, and Seventeen), it finds each group's Wikipedia page and then searches MusicBrainz for the same group. A match only counts as confirmed if both sources link to the same Wikidata ID.

The script checks the status code of every request, retries when MusicBrainz says to slow down, and keeps going if one lookup fails.

## Data files

- `musicbrainz_kpop_artists.json`: item data for 26 K-pop groups from MusicBrainz (name, country, Korean aliases, and tags)
- `musicbrainz_wikipedia_kpop_connections.csv`: one row per group, with its Wikidata ID, number of Wikipedia language links, Korean Wikipedia title, MusicBrainz match, and match status

## How to run it

1. Activate your virtual environment and install the libraries: `python -m pip install requests rich`
2. Replace the placeholder User-Agent in `HEADERS` with your own GitHub page and email
3. Run `python getting_culture.py` (it takes about 30 seconds because MusicBrainz only allows about one request per second)

## Comparing the two APIs

Neither API needed a key or an account, but both wanted a descriptive User-Agent so they could contact me if my script caused problems. MusicBrainz was a lot stricter though. It only allows about one request per second, and its documentation says it is mainly meant for developers of things like media players and music taggers. That tells me it expects lots of small apps looking up one artist at a time, not a researcher looking up a bunch of groups at once. This actually affected my results! On my first run, NewJeans came back as "not found," even though the group is definitely on MusicBrainz. The request had been rate limited, and my script originally treated that the same as having no results. I only noticed because NewJeans is so well known, and if it had been a smaller group I probably would have just believed it. Both APIs gave me clean JSON, but they made different things easy. Wikipedia made it easy to get a big list of groups at once, while MusicBrainz was better for detailed info about one group (like aliases and tags) but slow for getting many. Neither API links directly to the other, so I used Wikidata IDs to connect them, and all six of my groups matched. Both are run by nonprofits (the Wikimedia Foundation and the MetaBrainz Foundation) and depend on volunteer editors, so if either one changed its rules or started charging, a project like mine would be stuck. MusicBrainz is already only free for non-commercial use.

I thought the most interesting part was how each source decides what a group is "really" called. MusicBrainz uses the official stylization (BLACKPINK, TWICE, SEVENTEEN), while English Wikipedia uses normal capitalization (Blackpink, Twice). Korean Wikipedia uses Hangul for BTS, Twice, and Seventeen, but Latin letters for Blackpink, Stray Kids, and NewJeans. MusicBrainz even lists TVXQ's main name in Japanese (東方神起) with the Korean name only as an alias, and it lists NJZ (엔제이지) as an alias for NewJeans, so the group's name dispute actually shows up in the data. There were also gaps. Wikipedia language links ranged from 120 for BTS down to only 42 for NewJeans, and some MusicBrainz groups (GOT7, GFRIEND, NMIXX, and FTISLAND) had no Korean alias at all. The MusicBrainz tags were also really messy. Some were fan terms like "4th gen k-pop," some were notes for other editors like "fixme label mess," and BTS was even tagged "ai slop." This made me realize that both datasets show which fandoms had people willing to do the editing work, not just which groups matter.