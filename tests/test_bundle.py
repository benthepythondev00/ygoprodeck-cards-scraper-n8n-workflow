#!/usr/bin/env python3
"""Offline tests for the n8n workflow, GitHub Action runner and published bundle."""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOW_PATH = ROOT / "workflows" / "ygoprodeck-card-watch.json"
ACTOR_URL = "https://apify.com/benthepythondev/ygoprodeck-cards-scraper"
RUNNER_PATH = ROOT / "scripts" / "run_ygoprodeck_cards.py"


def load_runner():
    spec = importlib.util.spec_from_file_location("run_ygoprodeck_cards", RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class WorkflowBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
        cls.nodes = {node["name"]: node for node in cls.workflow["nodes"]}
        cls.runner = load_runner()

    def test_workflow_shape(self):
        self.assertEqual(
            self.workflow["name"],
            "Watch YGOPRODeck Yu-Gi-Oh cards with Slack and Google Sheets",
        )
        self.assertFalse(self.workflow["active"])
        self.assertEqual(self.workflow["settings"]["executionOrder"], "v1")
        self.assertEqual(self.workflow["versionId"], "ygoprodeck-card-watch-v1")
        expected = {
            "Weekly schedule",
            "Set watch settings",
            "Run Ygoprodeck Cards Scraper",
            "Compare card snapshot",
            "Send Slack digest",
            "Split card rows",
            "Append to Google Sheets",
        }
        self.assertTrue(expected.issubset(self.nodes))
        self.assertEqual(
            self.workflow["connections"]["Weekly schedule"]["main"][0][0]["node"],
            "Set watch settings",
        )
        self.assertEqual(
            self.workflow["connections"]["Run Ygoprodeck Cards Scraper"]["main"][0][0]["node"],
            "Compare card snapshot",
        )
        targets = [
            row["node"]
            for row in self.workflow["connections"]["Compare card snapshot"]["main"][0]
        ]
        self.assertEqual(targets, ["Send Slack digest", "Split card rows"])
        self.assertEqual(
            self.workflow["connections"]["Split card rows"]["main"][0][0]["node"],
            "Append to Google Sheets",
        )

    def test_notes_and_no_embedded_credentials(self):
        notes = [node for node in self.workflow["nodes"] if node["type"] == "n8n-nodes-base.stickyNote"]
        self.assertGreaterEqual(len(notes), 4)
        all_text = json.dumps(self.workflow)
        self.assertIn(ACTOR_URL, all_text)
        self.assertNotIn('"credentials"', all_text)
        self.assertNotIn("apify_api_", all_text)
        self.assertIn("Authorization: Bearer YOUR_APIFY_TOKEN", all_text)
        self.assertIn("ygoprodeckCardsSeen", all_text)
        self.assertIn("20", all_text)
        for node in self.workflow["nodes"]:
            self.assertIn("position", node)
            self.assertIn("typeVersion", node)

    def test_set_node_matches_actor_inputs(self):
        assignments = {
            row["name"]: row
            for row in self.nodes["Set watch settings"]["parameters"]["assignments"]["assignments"]
        }
        expected = {
            "query": "string",
            "maxResults": "number",
            "typeFilter": "string",
            "attributeFilter": "string",
            "archetypeFilter": "string",
            "slackWebhookUrl": "string",
        }
        for name, value_type in expected.items():
            self.assertIn(name, assignments)
            self.assertEqual(assignments[name]["type"], value_type)
        self.assertEqual(assignments["query"]["value"], "dark magician")
        self.assertEqual(assignments["maxResults"]["value"], 10)

    def test_http_node_maps_inputs_to_actor(self):
        params = self.nodes["Run Ygoprodeck Cards Scraper"]["parameters"]
        self.assertEqual(
            params["url"],
            "https://api.apify.com/v2/acts/benthepythondev~ygoprodeck-cards-scraper/run-sync-get-dataset-items",
        )
        self.assertEqual(params["method"], "POST")
        self.assertEqual(params["authentication"], "genericCredentialType")
        self.assertEqual(params["genericAuthType"], "httpHeaderAuth")
        body = params["body"]
        self.assertTrue(body.startswith("={{ JSON.stringify("))
        for field in ("query", "maxResults"):
            self.assertIn(field, body)

    def test_code_node_harness(self):
        proc = subprocess.run(
            ["node", str(ROOT / "tests" / "workflow_code_harness.mjs")],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("all checks passed", proc.stdout)

    def test_runner_build_and_parse(self):
        payload = self.runner.build_input(query="blue eyes", max_results=25)
        self.assertEqual(payload, {"query": "blue eyes", "maxResults": 25})
        self.assertEqual(self.runner.build_input(), {"query": "dark magician", "maxResults": 10})
        for bad in (
            {"query": ""},
            {"query": "x" * 301},
            {"max_results": 0},
            {"max_results": 1001},
            {"max_results": "abc"},
            {"max_results": True},
        ):
            with self.assertRaises(ValueError):
                self.runner.build_input(**bad)
        filters = self.runner.build_filters(
            type_filter="Effect Monster, Fusion Monster, effect monster",
            attribute_filter="DARK, LIGHT",
            archetype_filter=" Dark Magician ",
        )
        self.assertEqual(
            filters,
            {
                "type_filter": "Effect Monster, Fusion Monster",
                "attribute_filter": "DARK, LIGHT",
                "archetype_filter": "Dark Magician",
            },
        )
        with self.assertRaises(ValueError):
            self.runner.build_filters(type_filter=",".join(f"type{i}" for i in range(21)))
        with self.assertRaises(ValueError):
            self.runner.build_filters(archetype_filter="a" * 121)

        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        parsed = self.runner.parse_cards(
            rows + [
                {"status": "no_results"},
                {"id": "", "name": "No id"},
                {"id": "x", "name": ""},
                {"id": 46986414, "name": "Duplicate"},
            ],
            "dark magician",
        )
        self.assertEqual(len(parsed), 5)
        self.assertEqual(
            [row["card_id"] for row in parsed],
            ["46986414", "38033121", "43892408", "2501624", "50725996"],
        )
        base = next(row for row in parsed if row["card_id"] == "46986414")
        self.assertEqual(base["name"], "Dark Magician")
        self.assertEqual(base["card_type"], "Normal Monster")
        self.assertEqual(base["frame_type"], "normal")
        self.assertEqual(base["atk"], "2500")
        self.assertEqual(base["def"], "2100")
        self.assertEqual(base["level"], "7")
        self.assertEqual(base["race"], "Spellcaster")
        self.assertEqual(base["attribute"], "DARK")
        self.assertEqual(base["archetype"], "Dark Magician")
        self.assertEqual(base["typeline"], "Spellcaster, Normal")
        self.assertEqual(base["card_images_id"], "46986414")
        self.assertEqual(base["ygoprodeck_url"], "https://ygoprodeck.com/card/dark-magician-4003")
        self.assertEqual(base["source"], "YGOPRODeck cards")
        self.assertEqual(base["query"], "dark magician")
        fusion = next(row for row in parsed if row["card_id"] == "43892408")
        self.assertEqual(fusion["typeline"], "Dragon, Fusion, Effect")
        self.assertEqual(fusion["frame_type"], "fusion")
        self.assertEqual(len(self.runner.parse_cards({"data": [rows[0]]})), 1)
        self.assertEqual(len(self.runner.parse_cards({"items": [rows[0]]})), 1)

        self.assertEqual(
            [row["card_id"] for row in self.runner.filter_cards(parsed, type_filter="effect monster")],
            ["38033121", "2501624", "50725996"],
        )
        self.assertEqual(
            [row["card_id"] for row in self.runner.filter_cards(parsed, type_filter="fusion")],
            ["43892408"],
        )
        self.assertEqual(
            [row["card_id"] for row in self.runner.filter_cards(parsed, type_filter="normal monster")],
            ["46986414"],
        )
        self.assertEqual(len(self.runner.filter_cards(parsed, attribute_filter="dark")), 5)
        self.assertEqual(self.runner.filter_cards(parsed, attribute_filter="light"), [])
        self.assertEqual(len(self.runner.filter_cards(parsed, archetype_filter="dark magician")), 5)
        self.assertEqual(self.runner.filter_cards(parsed, archetype_filter="blue-eyes"), [])
        self.assertEqual(
            [row["card_id"] for row in self.runner.filter_cards(
                parsed, type_filter="effect", attribute_filter="DARK", archetype_filter="dark magician"
            )],
            ["38033121", "2501624", "50725996"],
        )

        light = self.runner.normalize_card(dict(
            rows[0],
            id=89631139,
            card_images_id=89631139,
            name="Blue-Eyes White Dragon",
            type="Normal Monster",
            attribute="LIGHT",
            archetype="Blue-Eyes",
            typeline=["Dragon", "Normal"],
            ygoprodeck_url="https://ygoprodeck.com/card/blue-eyes-white-dragon-4007",
        ), "blue eyes")
        self.assertEqual(light["attribute"], "LIGHT")
        self.assertEqual(light["typeline"], "Dragon, Normal")
        self.assertEqual(
            [row["card_id"] for row in self.runner.filter_cards(
                [base, light], type_filter="normal monster", attribute_filter="LIGHT", archetype_filter="blue-eyes"
            )],
            ["89631139"],
        )

    def test_runner_change_detection(self):
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        cards = self.runner.parse_cards(rows, "dark magician")
        raw_ids = {card["card_id"] for card in cards}
        changes, state = self.runner.detect_changes(
            cards,
            {"cards": {}},
            query="dark magician",
            raw_count=5,
            raw_ids=raw_ids,
            max_results=10,
        )
        self.assertEqual(len(changes), 5)
        self.assertTrue(all(change["change_type"] == "new" for change in changes))
        self.assertEqual(len(state["cards"]), 5)
        self.assertEqual(state["cards"]["46986414"]["query"], "dark magician")
        self.assertEqual(state["cards"]["46986414"]["atk"], "2500")
        again, state2 = self.runner.detect_changes(
            cards, state, query="dark magician", raw_count=5, raw_ids=raw_ids, max_results=10
        )
        self.assertEqual(again, [])
        self.assertEqual(state2["cards"], state["cards"])

        new_row = dict(rows[0], id=99900001, card_images_id=99900001, name="Dark Magician Test")
        extended = self.runner.parse_cards(rows + [new_row], "dark magician")
        changes, state = self.runner.detect_changes(
            extended,
            state,
            query="dark magician",
            raw_count=6,
            raw_ids={card["card_id"] for card in extended},
            max_results=10,
        )
        self.assertEqual([change["card_id"] for change in changes], ["99900001"])
        self.assertEqual(changes[0]["change_type"], "new")

        updated_rows = [
            dict(row, atk=3000, level=8) if row["id"] == 46986414 else row
            for row in rows
        ] + [new_row]
        updated_cards = self.runner.parse_cards(updated_rows, "dark magician")
        changes, state = self.runner.detect_changes(
            updated_cards,
            state,
            query="dark magician",
            raw_count=6,
            raw_ids={card["card_id"] for card in updated_cards},
            max_results=10,
        )
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["change_type"], "updated")
        self.assertEqual(changes[0]["changed_fields"], ["atk", "level"])
        self.assertEqual(changes[0]["previous"]["atk"], "2500")
        self.assertEqual(state["cards"]["46986414"]["atk"], "3000")

        errata_rows = [
            dict(row, atk=3000, level=8, desc="Updated card text.") if row["id"] == 46986414 else row
            for row in rows
        ] + [new_row]
        errata_cards = self.runner.parse_cards(errata_rows, "dark magician")
        changes, state = self.runner.detect_changes(
            errata_cards,
            state,
            query="dark magician",
            raw_count=6,
            raw_ids={card["card_id"] for card in errata_cards},
            max_results=10,
        )
        self.assertEqual(changes[0]["changed_fields"], ["description"])
        self.assertIn("description changed", self.runner.format_digest(changes))

        base = next(row for row in rows if row["id"] == 46986414)
        girl = next(row for row in rows if row["id"] == 38033121)
        pair = self.runner.parse_cards([base, girl], "dark magician")
        pair_changes, removal_state = self.runner.detect_changes(
            pair,
            {"cards": {}},
            query="dark magician",
            raw_count=2,
            raw_ids={"46986414", "38033121"},
            max_results=10,
        )
        self.assertEqual(len(pair_changes), 2)
        single = self.runner.parse_cards([base], "dark magician")
        changes, removal_state = self.runner.detect_changes(
            single,
            removal_state,
            query="dark magician",
            raw_count=1,
            raw_ids={"46986414"},
            max_results=10,
        )
        self.assertEqual([change["card_id"] for change in changes], ["38033121"])
        self.assertEqual(changes[0]["change_type"], "removed")
        self.assertNotIn("38033121", removal_state["cards"])
        changes, removal_state = self.runner.detect_changes(
            pair,
            removal_state,
            query="dark magician",
            raw_count=2,
            raw_ids={"46986414", "38033121"},
            max_results=10,
        )
        self.assertEqual(changes[0]["card_id"], "38033121")
        self.assertEqual(changes[0]["change_type"], "new")

        _, capped_state = self.runner.detect_changes(
            pair, {"cards": {}}, query="dark magician", raw_count=2, raw_ids={"46986414", "38033121"}, max_results=10
        )
        capped, capped_state = self.runner.detect_changes(
            single, capped_state, query="dark magician", raw_count=1, raw_ids={"46986414"}, max_results=1
        )
        self.assertEqual(capped, [])
        self.assertIn("38033121", capped_state["cards"])
        empty, capped_state = self.runner.detect_changes(
            [], capped_state, query="dark magician", raw_count=0, raw_ids=set(), max_results=10
        )
        self.assertEqual(empty, [])
        self.assertIn("38033121", capped_state["cards"])

        _, query_state = self.runner.detect_changes(
            pair, {"cards": {}}, query="dark magician", raw_count=2, raw_ids={"46986414", "38033121"}, max_results=10
        )
        changed_query, query_state = self.runner.detect_changes(
            single, query_state, query="blue eyes", raw_count=1, raw_ids={"46986414"}, max_results=10
        )
        self.assertEqual(changed_query, [])
        self.assertIn("38033121", query_state["cards"])
        self.assertEqual(query_state["cards"]["46986414"]["query"], "dark magician")

        _, filter_state = self.runner.detect_changes(
            pair, {"cards": {}}, query="dark magician", raw_count=2, raw_ids={"46986414", "38033121"}, max_results=10
        )
        filtered, filter_state = self.runner.detect_changes(
            single,
            filter_state,
            query="dark magician",
            raw_count=2,
            raw_ids={"46986414", "38033121"},
            max_results=10,
        )
        self.assertEqual(filtered, [])
        self.assertIn("38033121", filter_state["cards"])

        with tempfile.TemporaryDirectory() as tmp:
            state_path = pathlib.Path(tmp) / "nested" / "state.json"
            self.runner.save_state(state_path, state)
            roundtrip = self.runner.load_state(state_path)
            self.assertEqual(roundtrip, state)
            self.assertEqual(self.runner.load_state(pathlib.Path(tmp) / "missing.json"), {"cards": {}})
            bad = pathlib.Path(tmp) / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            self.assertEqual(self.runner.load_state(bad), {"cards": {}})

    def test_runner_format_digest(self):
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        cards = self.runner.parse_cards(rows, "dark magician")
        changes, state = self.runner.detect_changes(
            cards,
            {"cards": {}},
            query="dark magician",
            raw_count=5,
            raw_ids={card["card_id"] for card in cards},
            max_results=10,
        )
        digest = self.runner.format_digest(changes)
        self.assertEqual(self.runner.format_subject(changes), "YGOPRODeck card update: 5 new")
        self.assertIn("YGOPRODeck card update: 5 new", digest)
        self.assertIn("Dark Magician", digest)
        self.assertIn("Normal Monster", digest)
        self.assertIn("ATK 2500", digest)
        self.assertIn("DEF 2100", digest)
        self.assertIn("DARK", digest)
        self.assertIn("Level 7", digest)
        self.assertIn("Spellcaster", digest)
        self.assertIn("archetype: Dark Magician", digest)
        self.assertIn("https://ygoprodeck.com/card/dark-magician-4003", digest)
        self.assertIn(ACTOR_URL, digest)
        self.assertEqual(self.runner.format_digest([]), "YGOPRODeck cards: 0 changes")
        self.assertEqual(self.runner.change_counts(changes), {"new": 5, "updated": 0, "removed": 0})
        updated_payload = self.runner.parse_cards(
            [dict(row, atk=3000, level=8) if row["id"] == 46986414 else row for row in rows],
            "dark magician",
        )
        updated_changes, _ = self.runner.detect_changes(
            updated_payload,
            state,
            query="dark magician",
            raw_count=5,
            raw_ids={card["card_id"] for card in updated_payload},
            max_results=10,
        )
        updated_digest = self.runner.format_digest(updated_changes)
        self.assertIn("YGOPRODeck card update: 1 updated", updated_digest)
        self.assertIn("updated: atk 2500 -> 3000, level 7 -> 8", updated_digest)
        removed_digest = self.runner.format_digest([
            {
                "card_id": "38033121",
                "name": "Dark Magician Girl",
                "card_type": "Effect Monster",
                "change_type": "removed",
                "changed_fields": [],
                "previous": {},
            }
        ])
        self.assertIn("YGOPRODeck card update: 1 removed", removed_digest)
        self.assertIn("Dark Magician Girl (removed)", removed_digest)

    def test_cli_dry_run(self):
        proc = subprocess.run(
            [
                sys.executable, str(RUNNER_PATH), "--dry-run",
                "--query", "blue eyes",
                "--max-results", "25",
                "--type-filter", "Effect Monster, Fusion Monster",
                "--attribute-filter", "DARK, LIGHT",
                "--archetype-filter", "Dark Magician",
                "--state-file", "state.json",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["input"], {"query": "blue eyes", "maxResults": 25})
        self.assertEqual(data["state_file"], "state.json")
        self.assertEqual(
            data["filters"],
            {
                "type_filter": "Effect Monster, Fusion Monster",
                "attribute_filter": "DARK, LIGHT",
                "archetype_filter": "Dark Magician",
            },
        )

    def _serve(self, handler_cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server

    def test_cli_against_mock_apify_endpoint(self):
        captured = {}
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                captured["path"] = self.path
                captured["auth"] = self.headers.get("Authorization")
                captured["probe"] = self.headers.get("X-IE-Probe")
                captured["body"] = json.loads(self.rfile.read(length).decode("utf-8"))
                payload = json.dumps(rows).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out_path = pathlib.Path(tmp) / "cards.json"
                gh_path = pathlib.Path(tmp) / "github-output.txt"
                state_path = pathlib.Path(tmp) / "state.json"
                env = {k: v for k, v in os.environ.items() if k != "APIFY_TOKEN"}
                args = [
                    sys.executable, str(RUNNER_PATH),
                    "--token", "test-token",
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                    "--query", "dark magician",
                    "--max-results", "5",
                    "--type-filter", "normal monster",
                    "--state-file", str(state_path),
                    "--output", str(out_path),
                    "--github-output", str(gh_path),
                    "--probe",
                ]
                proc = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, timeout=60, env=env)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(captured["auth"], "Bearer test-token")
                self.assertEqual(captured["probe"], "1")
                self.assertIn("timeout=300", captured["path"])
                self.assertEqual(captured["body"], {"query": "dark magician", "maxResults": 5})
                written = json.loads(out_path.read_text(encoding="utf-8"))
                self.assertEqual([row["card_id"] for row in written], ["46986414"])
                self.assertEqual(written[0]["change_type"], "new")
                gh_text = gh_path.read_text(encoding="utf-8")
                self.assertIn("count=1", gh_text)
                self.assertIn("new_count=1", gh_text)
                self.assertIn("updated_count=0", gh_text)
                self.assertIn("removed_count=0", gh_text)
                self.assertIn("output_path=", gh_text)
                self.assertIn("YGOPRODECK_EOF", gh_text)
                saved_state = json.loads(state_path.read_text(encoding="utf-8"))
                self.assertEqual(list(saved_state["cards"]), ["46986414"])
                proc2 = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, timeout=60, env=env)
                self.assertEqual(proc2.returncode, 0, proc2.stderr)
                self.assertEqual(json.loads(out_path.read_text(encoding="utf-8")), [])
                self.assertIn("YGOPRODeck cards: 0 changes", proc2.stdout)
                self.assertEqual(len(json.loads(state_path.read_text(encoding="utf-8"))["cards"]), 1)
        finally:
            server.shutdown()
            server.server_close()

    def test_cli_reports_http_failure(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = b'{"error":{"message":"actor failed"}}'
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                state_path = pathlib.Path(tmp) / "state.json"
                original = json.dumps({"cards": {"keep": {"name": "Keep"}}})
                state_path.write_text(original, encoding="utf-8")
                proc = subprocess.run(
                    [
                        sys.executable, str(RUNNER_PATH),
                        "--token", "test-token",
                        "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                        "--state-file", str(state_path),
                        "--output", str(pathlib.Path(tmp) / "cards.json"),
                    ],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    timeout=60,
                )
                self.assertEqual(proc.returncode, 1)
                self.assertIn("HTTP 500", proc.stderr)
                self.assertEqual(state_path.read_text(encoding="utf-8"), original)
        finally:
            server.shutdown()
            server.server_close()

    def test_committed_real_run_and_snapshot(self):
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 5)
        required = {
            "id", "card_images_id", "name", "type", "atk", "def", "desc", "race", "level",
            "typeline", "archetype", "attribute", "frametype", "ygoprodeck_url", "source", "scraped_at",
        }
        for row in rows:
            self.assertTrue(required.issubset(row), required - set(row))
            self.assertNotEqual(row.get("status"), "no_results")
        names = {row["name"] for row in rows}
        self.assertIn("Dark Magician", names)
        self.assertIn("Dark Magician Girl", names)
        ids = {row["id"] for row in rows}
        self.assertIn(46986414, ids)
        self.assertIn(38033121, ids)
        input_data = json.loads((ROOT / "examples" / "input-real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(input_data, {"query": "dark magician", "maxResults": 5})
        snapshot = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["actor"], "benthepythondev/ygoprodeck-cards-scraper")
        self.assertEqual(snapshot["actor_id"], "id8IRTM02fcRrpfAX")
        self.assertEqual(snapshot["store_url"], ACTOR_URL)
        prices = {event["event"]: event["price_usd"] for event in snapshot["pricing_events"]}
        self.assertIn("apify-actor-start", prices)
        self.assertIn("apify-default-dataset-item", prices)
        self.assertEqual(prices["apify-actor-start"], 0.00005)
        self.assertEqual(prices["apify-default-dataset-item"], 0.0025)

    def test_docs_and_metadata(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for needle in (
            "n8n", ACTOR_URL, "Import from File", "Authorization: Bearer", "GitHub Action",
            "FAQ", "YGOPRODeck", "20 requests per 1 second", "4K Media Inc", "dark magician",
        ):
            self.assertIn(needle, readme)
        self.assertNotIn("OPENAI_API_KEY", readme)
        self.assertNotIn("ANTHROPIC_API_KEY", readme)
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("n8n", llms)
        self.assertIn(ACTOR_URL, llms)
        self.assertIn("ygoprodeck-card-watch.json", llms)
        action = (ROOT / "action.yml").read_text(encoding="utf-8")
        for needle in ("using: composite", "apify_token", "github.action_path", "output_path", "state_file", "query", "archetype_filter"):
            self.assertIn(needle, action)
        listing = (ROOT / "docs" / "listing-research.md").read_text(encoding="utf-8")
        for heading in (
            "# Listing research:", "## Search terms", "## Rivals", "## Applied",
            "## Feature baseline", "## AI search",
        ):
            self.assertIn(heading, listing)
        launch = (ROOT / "docs" / "launch-plan.md").read_text(encoding="utf-8")
        for heading in ("# Launch week:", "## Day 1", "## Day 2-3", "## Day 4-7", "## Measure"):
            self.assertIn(heading, launch)
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or "tests" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for bad in (
                "github.io", "stripe.com", "gumroad.com", "rapidapi.com",
                "paypal.com", "lemonsqueezy", "apify_api_",
            ):
                self.assertNotIn(bad, text.lower(), f"{bad} in {path.relative_to(ROOT)}")
            if path.suffix != ".json":
                self.assertNotIn("\u2014", text, f"em dash in {path.relative_to(ROOT)}")
                self.assertNotIn("\u2013", text, f"en dash in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
