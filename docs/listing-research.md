# Listing research: YGOPRODeck Card Watch with n8n, Google Sheets and Slack (github)

Date: 2026-12-18
Store: github

## Search terms

- `ygoprodeck n8n`: rank before: not found of 0 (GitHub repository search 2026-12-18; n8n template search `ygoprodeck` returned `totalWorkflows: 0`)
- `yugioh n8n`: rank before: not found of 0 (GitHub repository search 2026-12-18; n8n template search `yugioh` returned `totalWorkflows: 0`)
- `ygoprodeck`: rank before: #1 of 9 (Apify Store API search 2026-12-18; our Actor `benthepythondev/ygoprodeck-cards-scraper`)
- `ygoprodeck cards`: rank before: #44 of 100 (Apify Store API search 2026-12-18; our Actor)
- `yugioh`: rank before: not found of 13 (Apify Store API search 2026-12-18; our Actor; sibling `benthepythondev/yugioh-cards-scraper` is a separate Actor)
- `yu-gi-oh`: rank before: not found of 100 (Apify Store API search 2026-12-18; our Actor)

## Rivals

- [Cardmarket Scraper - Pokemon Card & Booster Box Prices](https://apify.com/lowlanddata/cardmarket-price-guide): "Daily Cardmarket prices for Pokemon, Magic, Yu-Gi-Oh and 18 more games: single cards and sealed products like booster boxes and ETBs. Trend, low, 1/7/30-day averages."; from $0.86 per 1,000 results on the Store page (Free plan $0.001 per result plus $0.005 start, 18 December 2026); 45 total users, 9 monthly users, no ratings; leads with numeric Cardmarket price history and no n8n workflow or GitHub Action.
- [TCGplayer Pokemon Card Scraper](https://apify.com/parseforge/tcgplayer-scraper): "Scrape TCGplayer Pokemon card listings by search query, set, rarity, or card type. Returns card name, set, rarity, market price, and product URL. No API key required."; from $23.99 per 1,000 result items on the Store page; 39 total users, 1 monthly user, 3.0 stars from 3 ratings with no written reviews; leads with Pokemon TCGplayer market prices and no n8n workflow or GitHub Action.
- [TCGplayer Scraper](https://apify.com/solidcode/tcgplayer-scraper): "$3.0 / 1K Extract trading card prices and seller listings from TCGplayer - market, median, and lowest prices plus seller offers and optional sales history for Magic, Pokemon, Yu-Gi-Oh!, Lorcana, and more."; from $3.00 per 1,000 results on the Store page; 29 total users, 8 monthly users, no ratings; leads with TCGplayer seller listings and prices across eight TCGs and no n8n workflow or GitHub Action.
- [Yu-Gi-Oh Card and Price Scraper](https://apify.com/parselab/yugioh-cards-prices-scraper): "Search Yu-Gi-Oh cards by name, type, attribute, archetype, set, ATK, ban list or price. Get TCGplayer, Cardmarket, eBay, Amazon and CoolStuffInc prices, the price of every printing and rarity, and ban list status."; from $12.75 per 1,000 results on the Store page (Free plan returns up to 10 cards per run); 2 total users, 1 monthly user, no ratings and 0 open issues; leads with five-vendor prices, ban list status and printing details, and no n8n workflow or GitHub Action.
- [Yu-Gi-Oh Card Database & Prices - YGOProDeck API Wrapper](https://apify.com/jungle_synthesizer/ygoprodeck-yugioh-cards-api-wrapper): "A complete Yu-Gi-Oh card database pulled from YGOProDeck: search by type, race, attribute, level, or archetype; fetch by exact name; walk a set or banlist; or grab the full ~13k-card corpus. Includes rules text, every printing, banlist status, and live marketplace prices."; from $0.40 per 1,000 records scraped ($0.10 start, $0.0005 per record, 18 December 2026); 2 total users, 1 monthly user, no ratings and 0 open issues; leads with the full corpus, every printing and live prices, and no n8n workflow or GitHub Action.
- [Yugioh Scraper - No Login, $3/1k](https://apify.com/velvety_bedbug/yugioh-scraper): "Scrapes Yu-Gi-Oh! card data from the YGOProDeck API - cards, search, and card sets. No login or cookies. MCP-ready for AI agents. $3 per 1,000 records."; from $3.00 per 1,000 results; 2 total users, 1 monthly user, no ratings and 0 open issues; leads with endpoint selection for cards, search and sets and no n8n workflow or GitHub Action.

## Applied

- Title: `YGOPRODeck Card Watch with n8n, Google Sheets and Slack`
- Repository: `benthepythondev00/ygoprodeck-cards-scraper-n8n-workflow` with tag `v1.0.0` so the GitHub Action is usable as `uses: benthepythondev00/ygoprodeck-cards-scraper-n8n-workflow@v1.0.0`
- Headline: Importable n8n workflow and GitHub Action that run the Ygoprodeck Cards Scraper Apify Actor, keep a snapshot of card IDs from the YGOPRODeck API, report new, changed and removed Yu-Gi-Oh cards, and send a digest to Slack with optional Google Sheets rows.
- Description: Leads with the concrete output (card_id, name, card_type, frame_type, description, atk, def, level, race, attribute, archetype, typeline, card_images_id, ygoprodeck_url, source, scraped_at, change_type, changed_fields, first_seen, last_seen, query), both delivery paths (n8n and GitHub Action), static-data or state-file change detection, capped-run and empty-run protection, local type, attribute and archetype filters and dated Apify cost facts. FAQ answers buyer questions about cost, dedupe, API keys, query scope, numeric prices, filters and empty runs.
- Why: No n8n workflow or GitHub Action exists for `ygoprodeck-cards-scraper` (GitHub repository searches `ygoprodeck n8n` and `yugioh n8n` returned 0 repositories on 2026-12-18; n8n template searches for `ygoprodeck`, `yugioh` and `yu-gi-oh` returned `totalWorkflows: 0`). The six closest Apify listings ship no n8n workflow or GitHub Action; the direct YGOProDeck wrappers have 2 total users each and no ratings, and the category leaders with 29 to 45 users are price or TCGplayer scrapers whose prices our workflow compares against on the Actor page. Our workflow calls the Actor at $0.00005 start plus $0.0025 per saved card on Free (Store from $2.00 per 1,000 results) and adds deterministic new, changed and removed card alerts with Slack and Sheets delivery.

## Feature baseline

- Structured card records with card name and set or game: baseline (6 of 6 rivals: lowlanddata, parseforge/tcgplayer, solidcode, parselab, jungle_synthesizer, velvety_bedbug); ours: yes, tested by test_committed_real_run_and_snapshot and test_runner_build_and_parse
- Query or filter targeting: baseline (6 of 6 rivals); ours: yes, tested by test_set_node_matches_actor_inputs and test_runner_build_and_parse
- Result cap (`maxItems` or `maxResults`): baseline (6 of 6 rivals); ours: yes, tested by test_set_node_matches_actor_inputs and test_runner_build_and_parse
- Numeric marketplace prices in rows: baseline (5 of 6 rivals: lowlanddata, parseforge/tcgplayer, solidcode, parselab, jungle_synthesizer); ours: missing (the Actor returns YGOPRODeck metadata and the card page URL, not numeric marketplace prices)
- Scheduled execution (Apify schedules or external cron): baseline (6 of 6 rivals are Apify Actors, which Apify schedules; lowlanddata and parselab mention scheduling on their pages); ours: yes, tested by test_workflow_shape and the Action cron example in README
- No LLM provider key required: baseline (6 of 6 rivals); ours: yes, no LLM key or provider appears in the bundle, checked by test_docs_and_metadata
- No external database required: baseline (6 of 6 rivals); ours: yes, tested by test_code_node_harness with n8n workflow static data and test_runner_change_detection with a JSON state file
- YGOPRODeck card fields (attribute, ATK, DEF, level, race, archetype, card text): present in 2 of 6 rivals (parselab, jungle_synthesizer); ours: yes, tested by test_committed_real_run_and_snapshot and test_runner_build_and_parse
- Snapshot change detection for new, updated and removed cards: differentiator (0 of 6 rivals); ours: yes, tested by test_code_node_harness and test_runner_change_detection
- Capped-run and empty-run protection against false removals: differentiator (0 of 6 rivals); ours: yes, tested by test_code_node_harness and test_runner_change_detection
- Importable n8n workflow: differentiator (0 of 6 rivals); ours: yes, tested by test_workflow_shape, test_set_node_matches_actor_inputs and test_http_node_maps_inputs_to_actor
- GitHub Action with state file and release in the same package: differentiator (0 of 6 rivals); ours: yes, tested by test_cli_against_mock_apify_endpoint and published as tag `v1.0.0`

## AI search (GEO/AEO)

- "How do I get n8n alerts for new Yu-Gi-Oh cards?": answered by README "Quick start in n8n" and the workflow sticky notes.
- "Is there an n8n workflow for ygoprodeck-cards-scraper?": answered by README intro and `workflows/ygoprodeck-card-watch.json`.
- "Can I run the Ygoprodeck Cards Scraper from GitHub Actions?": answered by README "GitHub Action" and `action.yml`.
- "How much does the Ygoprodeck Cards Scraper cost per run?": answered by README "Cost" with dated Free plan prices.
- "Does the YGOPRODeck API need an API key or what is its rate limit?": answered by README "Data source, API status and responsible use" (20 requests per 1 second, free to use, no key).
- "Does the workflow return numeric Yu-Gi-Oh card prices?": answered by README FAQ "How is this different from a Yu-Gi-Oh price scraper?".
- "What happens when a Yu-Gi-Oh card disappears from a query result?": answered by README "How the change detection works" and FAQ "How does change detection avoid false removals?".

## Rank after live

(day 7 and day 30 reads are appended here by the engine)
