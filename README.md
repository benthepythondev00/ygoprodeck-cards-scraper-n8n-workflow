# YGOPRODeck Card Watch with n8n, Google Sheets and Slack

This repository contains an importable **n8n workflow** and a matching **GitHub Action** that run the [Ygoprodeck Cards Scraper](https://apify.com/benthepythondev/ygoprodeck-cards-scraper) Apify Actor on a schedule. Each run compares the returned Yu-Gi-Oh card records with the previous snapshot, reports new cards, changed card records and cards that disappeared from a complete query result, and sends a digest to Slack with optional Google Sheets rows. It is built for Yu-Gi-Oh collectors tracking a card or archetype, deck builders watching a new set or errata, and card shops or fan apps keeping a YGOPRODeck card table in sync.

The workflow needs one Apify API token and n8n workflow static data. It needs no database, LLM key or separate scraping code. The Actor reads the public YGOPRODeck API without a login or API key.

## What is in this repository

- `workflows/ygoprodeck-card-watch.json`: importable n8n workflow with sticky notes, a Set node for every watch setting, snapshot change detection, a Slack digest and Google Sheets append.
- `action.yml` and `scripts/run_ygoprodeck_cards.py`: composite GitHub Action and standard-library Python CLI that run the same Actor, write a JSON array of card rows plus a plain-text digest, and keep state in an optional JSON file.
- `examples/real-run.json`: five real card rows from the live Actor run on 18 December 2026 (run `xRm6DHlYLDDPkyUgg`, dataset `mZIVkQvkcc4H3zssk`, build 1.0.1). Rows include `Dark Magician` (`46986414`, `Normal Monster`, ATK 2500, DEF 2100, Level 7) and `Dark Magician Girl` (`38033121`, `Effect Monster`, ATK 2000, DEF 1700, Level 6).
- `examples/input-real-run.json`: the input used for the live run (`query: "dark magician"`, `maxResults: 5`).
- `data/actor.json`: snapshot of the public Apify Store metadata and pricing events.
- `tests/`: offline tests for the workflow JSON, the Code node logic, the runner CLI and the published bundle.
- `docs/listing-research.md` and `docs/launch-plan.md`: listing research and launch notes.

## Quick start in n8n

1. Create an n8n **HTTP Request** credential of type **Header Auth**. Set the header name to `Authorization` and the value to `Bearer YOUR_APIFY_TOKEN` (the full header looks like `Authorization: Bearer YOUR_APIFY_TOKEN`). Never put a token in the workflow JSON.
2. In n8n, create a new workflow, choose **Import from File** and select `workflows/ygoprodeck-card-watch.json`.
3. Open **Set watch settings** and edit the watch values. The default runs the Actor query `dark magician` with `maxResults` 10 and leaves the Slack webhook placeholder to replace.
4. Select your Header Auth credential on **Run Ygoprodeck Cards Scraper**.
5. Replace the Slack webhook URL in **Set watch settings** and the Google Sheet ID on **Append to Google Sheets**. Disable either destination node if you only need one.
6. Click **Execute workflow** once to seed the snapshot, then activate **Weekly schedule**. The first run reports every returned card as new. Later runs report only new cards, changed card records and cards missing from a complete result.

If the Actor returns no rows, or every returned card matches the stored snapshot, the Code node returns no items and the Slack and Sheets nodes are skipped. The Actor itself fails the run when its upstream query matches no card, so n8n marks that execution failed and keeps the previous snapshot.

## Watch settings

| Setting | Default | What it does |
|---|---|---|
| `query` | `dark magician` | Card name or partial name passed to the Actor as its fuzzy `fname` search. Examples: `dark magician`, `blue eyes`, `snake eye`. |
| `maxResults` | `10` | Maximum cards returned by the Actor. Accepts 1 to 1000. |
| `typeFilter` | empty | Comma-separated local filter on card type or frame type, such as `Effect Monster, Fusion Monster`, or the short frame values `effect, fusion`. Case-insensitive. |
| `attributeFilter` | empty | Comma-separated local filter on card attribute, such as `DARK, LIGHT, EARTH, WATER, FIRE, WIND, DIVINE`. Case-insensitive. |
| `archetypeFilter` | empty | Comma-separated local case-insensitive substring filter on the archetype, such as `Dark Magician, Blue-Eyes`. |
| `slackWebhookUrl` | placeholder | Slack incoming webhook used by **Send Slack digest**. |

The HTTP Request node sends the Actor input schema fields `query` and `maxResults`. `typeFilter`, `attributeFilter` and `archetypeFilter` are applied locally in the Code node after the Actor returns rows.

## How the change detection works

The Code node keeps a snapshot of every card it has seen in n8n workflow static data under `ygoprodeckCardsSeen`, keyed by the card ID.

- **new**: the card ID is not in the snapshot. The first run reports every returned card as new.
- **updated**: the card ID is in the snapshot and a tracked field differs (`name`, `card_type`, `frame_type`, `description`, `atk`, `def`, `level`, `race`, `attribute`, `archetype`, `typeline`, `card_images_id`, `ygoprodeck_url`).
- **removed**: the card ID was in the snapshot for the same query and is missing from a complete result. A run is complete when it returned more than 0 rows and fewer than `maxResults` rows. Capped runs and empty runs never report removals, so a truncated result or a temporary upstream failure does not look like a drop.
- **filtered rows**: a card returned by the Actor but excluded by a local filter stays in the snapshot and is not reported as removed.
- **query changes**: removal checks only apply to snapshot entries stored with the same `query`. Changing the query does not mark old cards as removed.

## Output fields

Each changed card becomes one row with these fields:

| Field | Example from the live run |
|---|---|
| `card_id` | `46986414` |
| `name` | `Dark Magician` |
| `card_type` | `Normal Monster` |
| `frame_type` | `normal` |
| `description` | `''The ultimate wizard in terms of attack and defense.''` |
| `atk` | `2500` |
| `def` | `2100` |
| `level` | `7` |
| `race` | `Spellcaster` |
| `attribute` | `DARK` |
| `archetype` | `Dark Magician` |
| `typeline` | `Spellcaster, Normal` |
| `card_images_id` | `46986414` |
| `ygoprodeck_url` | `https://ygoprodeck.com/card/dark-magician-4003` |
| `source` | `YGOPRODeck cards` |
| `scraped_at` | `2026-12-18T03:16:23.638685+00:00` |
| `change_type` | `new`, `updated` or `removed` |
| `changed_fields` | `["atk", "level"]` |
| `first_seen` | first run timestamp for this card ID |
| `last_seen` | current run timestamp |
| `query` | `dark magician` |

The Actor returns `typeline` as an array, such as `["Spellcaster", "Normal"]`; this workflow joins it with commas so the value is ready for Slack and Google Sheets. Spell and Trap cards can have empty ATK, DEF or level values; fields the source does not publish stay empty and the workflow does not invent them.

## GitHub Action

The same repository ships a composite GitHub Action for scheduled or CI runs without n8n:

```yaml
name: YGOPRODeck card digest

on:
  schedule:
    - cron: "0 8 * * 1"
  workflow_dispatch:

jobs:
  ygoprodeck-cards:
    runs-on: ubuntu-latest
    steps:
      - uses: benthepythondev00/ygoprodeck-cards-scraper-n8n-workflow@v1.0.0
        with:
          apify_token: ${{ secrets.APIFY_TOKEN }}
          query: "blue eyes"
          max_results: "25"
          type_filter: ""
          attribute_filter: "LIGHT"
          archetype_filter: "Blue-Eyes"
          state_file: "ygoprodeck-cards-state.json"
          output_path: "ygoprodeck-cards.json"
```

The Action writes the JSON array to `output_path`, updates the optional `state_file` so later runs report only new, changed or removed card IDs, and exposes six outputs: `count`, `new_count`, `updated_count`, `removed_count`, `digest` and `output_path`. Use the digest in a Slack or email step. Commit or cache the state file if you want change detection across workflow runs. Leave `state_file` empty to report every returned card as new.

Run the same runner locally with Python 3.9 or newer:

```bash
APIFY_TOKEN=your_token python3 scripts/run_ygoprodeck_cards.py \
  --query "dark magician" \
  --max-results 10 \
  --type-filter "Effect Monster" \
  --attribute-filter "DARK" \
  --archetype-filter "Dark Magician" \
  --state-file ygoprodeck-cards-state.json \
  --output ygoprodeck-cards.json
```

Add `--dry-run` to print the Actor input and filters without making a request.

## Cost

The workflow and runner code are MIT licensed and free. Apify bills the Actor separately under pay-per-event pricing. Every run charges a start event plus the per-result event for each card the Actor saves to its dataset.

As of 18 December 2026, the Apify Store page listed the Actor from $2.00 per 1,000 results, and the Free plan event prices were $0.00005 per run start and $0.0025 per saved card (about $2.50 per 1,000 results plus the start event). Bronze is $0.000045 per start and $0.00225 per card, Silver $0.0000425 and $0.002125, Gold $0.00004 and $0.002. A run saving 10 cards costs about $0.025 plus the start event and platform usage; a 100-card run costs about $0.25. Check the [Actor page](https://apify.com/benthepythondev/ygoprodeck-cards-scraper) for current rates before your first paid run.

The n8n snapshot comparison and local filters run after the Actor returns rows, so a scheduled run still pays for every card the Actor saves, including cards from earlier runs. Keep `maxResults` small, pick a weekly schedule unless a new set is releasing, and use `query` to narrow the result before Apify save events are charged.

## Data source, API status and responsible use

The Actor reads public card records from the YGOPRODeck API v7 at `https://db.ygoprodeck.com/api/v7/cardinfo.php`. On 18 December 2026 the [YGOPRODeck API guide](https://ygoprodeck.com/api-guide/) stated: "The rate limit is 20 requests per 1 second. If you exceed this, you are blocked from accessing the API for 1 hour." The same guide states: "While our API is and always will be completely free to use, please consider white-listing YGOPRODeck.com on your adblocker." The Actor works without an API key, and the search probe `?fname=dark%20magician&num=3&offset=0` answered HTTP 200 on 18 December 2026. The Actor sends one request per run with retries and bounded input.

The [YGOPRODeck about page](https://ygoprodeck.com/about/) states: "The literal and graphical information presented on this site about Yu-Gi-Oh!, including card images, the attribute, level/rank and type symbols, and card text, is copyright 4K Media Inc, a subsidiary of Konami Digital Entertainment, Inc. This website is not produced by, endorsed by, supported by, or affiliated with 4k Media or Konami Digital Entertainment." Card names, images, symbols and game marks belong to their owners. This repository wraps the already-listed Apify Actor and adds no new scraping code. It is an independent automation package and is not affiliated with or endorsed by YGOPRODeck, 4K Media, Konami Digital Entertainment or the Yu-Gi-Oh! brand owners. Review the API guide and your own obligations before scheduling runs for a commercial product.

## Compared with other Yu-Gi-Oh and trading-card tools

| Option | What it offers | How this repository differs |
|---|---|---|
| [Cardmarket Scraper - Pokemon Card & Booster Box Prices](https://apify.com/lowlanddata/cardmarket-price-guide) | Daily Cardmarket prices for Pokemon, Magic, Yu-Gi-Oh and 18 more games: single cards and sealed products, with trend, low and 1/7/30-day averages; from $0.86 per 1,000 results on the Store page (Free plan $0.001 per result plus $0.005 start); 45 total users and 9 monthly users; no ratings; Free plan runs stop at 5 rows; no n8n workflow or GitHub Action. | Wraps the $2.00 per 1,000 results YGOPRODeck metadata Actor and adds snapshot change detection, local type, attribute and archetype filters, Slack and Sheets delivery, and a GitHub Action. lowlanddata returns numeric Cardmarket price history, which this workflow does not. |
| [TCGplayer Pokemon Card Scraper](https://apify.com/parseforge/tcgplayer-scraper) | TCGplayer Pokemon card listings by search query, set, rarity or card type: name, set, rarity, market price and product URL; from $23.99 per 1,000 result items; 39 total users and 1 monthly user; 3.0 stars from 3 ratings with no written reviews; no n8n workflow or GitHub Action. | Covers Yu-Gi-Oh card records from the YGOPRODeck API with new, updated and removed card alerts plus Slack and Sheets delivery; parseforge returns Pokemon market prices, while ours returns no numeric prices. |
| [TCGplayer Scraper](https://apify.com/solidcode/tcgplayer-scraper) | TCGplayer prices and seller listings across eight trading card games, with market, median and lowest prices plus optional sales history; from $3.00 per 1,000 results on the Store page; 29 total users and 8 monthly users; no ratings; no n8n workflow or GitHub Action. | Focuses on the YGOPRODeck card catalog and ships an importable n8n workflow, GitHub Action and snapshot differencing; solidcode returns TCGplayer seller prices that ours does not. |
| [Yu-Gi-Oh Card and Price Scraper](https://apify.com/parselab/yugioh-cards-prices-scraper) | Search Yu-Gi-Oh cards by name, type, attribute, archetype, set, ATK, DEF, ban list or price, with TCGplayer, Cardmarket, eBay, Amazon and CoolStuffInc prices; from $12.75 per 1,000 results on the Store page; 2 total users and 1 monthly user; no ratings and 0 open issues; Free plan returns up to 10 cards per run; no n8n workflow or GitHub Action. | Tracks card metadata changes with capped-run protection and sends the digest to Slack and Google Sheets; parselab returns five vendor prices and ban list status that ours does not. |
| [Yu-Gi-Oh Card Database & Prices - YGOProDeck API Wrapper](https://apify.com/jungle_synthesizer/ygoprodeck-yugioh-cards-api-wrapper) | Complete YGOProDeck database with type, race, attribute, level, archetype, set and banlist filters, every printing and marketplace prices; from $0.40 per 1,000 records scraped ($0.10 start, $0.0005 per record); 2 total users and 1 monthly user; no ratings and 0 open issues; no n8n workflow or GitHub Action. | Adds scheduled watcher delivery around the $0.0025 per-card Actor: new, updated and removed alerts, local filters, Slack digest and Google Sheets; jungle_synthesizer returns numeric prices and printing data that ours does not. |
| [Yugioh Scraper - No Login, $3/1k](https://apify.com/velvety_bedbug/yugioh-scraper) | YGOProDeck cards, search and card sets with an endpoint selector, search term, card type and max items; from $3.00 per 1,000 results; 2 total users and 1 monthly user; no ratings and 0 open issues; no n8n workflow or GitHub Action. | Uses the $0.0025 per-card Actor with change detection and delivery to Slack and Sheets; velvety_bedbug offers endpoint modes and set listings, ours focuses on watch alerts for one query per workflow. |
| [Yu-Gi-Oh! Card Database Scraper](https://apify.com/parseforge/yugioh-card-database-scraper) | Yu-Gi-Oh card records from the official database with name, type, race, attribute, archetype, ban list status and combination filters; from $12.00 per 1,000 result items; 2 total users and 0 monthly users; no ratings; no n8n workflow or GitHub Action. | Uses YGOPRODeck card IDs and deck URLs and ships an importable n8n workflow and GitHub Action with snapshot alerts; parseforge includes ban list status that ours does not. |
| [Ygoprodeck Yu Gi Oh Cards](https://apify.com/bigibyte/ygoprodeck-yu-gi-oh-cards) | Yu-Gi-Oh card metadata, market prices and set catalogs with fuzzy search, attribute or archetype filters; free Actor, pay per platform usage; 2 total users and 1 monthly user; no ratings; no n8n workflow or GitHub Action. | Adds deterministic new, changed and removed card alerts with Slack and Sheets; bigibyte is free to use and returns marketplace prices, while ours charges Apify per-event prices and returns no prices. |
| n8n template search | `https://api.n8n.io/api/templates/search?search=ygoprodeck`, `?search=yugioh` and `?search=yu-gi-oh` each returned `totalWorkflows: 0` on 18 December 2026. GitHub repository searches `ygoprodeck n8n` and `yugioh n8n` returned 0 repositories. | This is the first published n8n workflow and GitHub Action for `ygoprodeck-cards-scraper`, with offline tests and a committed live run. |

## FAQ

### What does the workflow return?
One row per new, updated or removed Yu-Gi-Oh card with card ID, name, card type, frame type, card text, ATK, DEF, level, race, attribute, archetype, joined typeline, image ID, YGOPRODeck URL, source, scrape timestamp, change type, changed fields, first-seen, last-seen and the query.

### How is this different from a Yu-Gi-Oh price scraper?
Price scrapers return numeric TCGplayer, Cardmarket, eBay, Amazon or CoolStuffInc prices, and some add ban list status or printing data. This workflow tracks the YGOPRODeck card catalog: which cards match your query, which card IDs are new, which records changed and which cards disappeared from a complete result. It links each card to its YGOPRODeck page and returns no numeric marketplace prices.

### Does it need a YGOPRODeck API key or a YGOPRODeck account?
No. The Actor reads public records from the YGOPRODeck API without a key. Only your Apify API token is needed to run the Actor.

### Can I track a whole archetype, one attribute or a card type?
Yes. Put a name fragment in `query` and narrow the returned rows with `typeFilter`, `attributeFilter` and `archetypeFilter`. The Actor caps the output at `maxResults` (1 to 1000). The fuzzy `query` searches card names, so combine a broad name fragment with the local filters when you want an archetype or attribute slice. Keep `maxResults` low to keep the per-card charges small.

### Why does a repeated scheduled run still cost money?
Apify charges per card the Actor saves to its dataset before the Code node compares rows with the snapshot. A weekly run that returns the same 10 cards still costs about 10 per-card events. A run with 0 returned rows has no per-card event, but this Actor treats a no-match query as a failed run.

### What happens when a run returns no rows or fails?
The Actor fails its run when the upstream API returns no matching records, so the run-sync endpoint returns HTTP 400 and n8n marks the HTTP Request node as failed before the digest nodes. The runner exits non-zero and keeps the previous state file. A literal `status: "no_results"` marker, if one is ever returned, is ignored and never reported as a removal.

### How does change detection avoid false removals?
Removed cards are reported only when the Actor returned at least one row and fewer than `maxResults` rows. A capped result (`rows == maxResults`) or a zero-row response never reports removals. Locally filtered cards stay in the state and only the same query's stored rows are checked for removals.

### Can I monitor several queries or only one?
The n8n workflow and the GitHub Action run one query per execution. Duplicate the workflow or add the Action step again with another `query` if you need several searches; each copy keeps its own state file or workflow static data.

### Can I run it without n8n?
Yes. The composite GitHub Action or `scripts/run_ygoprodeck_cards.py` runs the same Actor from any GitHub Actions workflow or Python 3.9+ environment and writes the changed rows plus a digest.

### Does it send a Slack message when nothing changed?
No. When the snapshot has no new, changed or removed cards, the Code node returns no items, so the Slack and Google Sheets nodes are skipped.

## Development

```bash
python3 -m unittest discover -s tests -v
node tests/workflow_code_harness.mjs
python3 scripts/generate_snapshot.py --check
```

The test suite validates the workflow structure, input mapping, empty-result and HTTP-failure handling, snapshot change detection, capped-run protection, local filters, digest format, mock HTTP requests, the committed real run and the live Actor snapshot.

## Attribution

Built on the **Ygoprodeck Cards Scraper** Actor by benthepythondev on Apify: [https://apify.com/benthepythondev/ygoprodeck-cards-scraper](https://apify.com/benthepythondev/ygoprodeck-cards-scraper). Use the Actor page for the live input schema, output schema and pricing. Every digest ends with `Powered by https://apify.com/benthepythondev/ygoprodeck-cards-scraper`.
