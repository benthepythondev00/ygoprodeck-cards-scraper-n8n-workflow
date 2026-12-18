import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const workflow = JSON.parse(
  fs.readFileSync(path.join(root, 'workflows', 'ygoprodeck-card-watch.json'), 'utf8')
);
const node = workflow.nodes.find((item) => item.type === 'n8n-nodes-base.code');
assert.ok(node, 'workflow must contain the Code node');
assert.equal(node.name, 'Compare card snapshot');
const code = node.parameters.jsCode;

const realRows = JSON.parse(
  fs.readFileSync(path.join(root, 'examples', 'real-run.json'), 'utf8')
);
const baseCard = realRows.find((row) => row.id === 46986414);
const girlCard = realRows.find((row) => row.id === 38033121);
const fusionCard = realRows.find((row) => row.id === 43892408);

const settings = {
  query: 'dark magician',
  maxResults: 10,
  typeFilter: '',
  attributeFilter: '',
  archetypeFilter: '',
  slackWebhookUrl: 'https://hooks.slack.com/services/REPLACE/WITH/YOUR/WEBHOOK',
};

function runCode(input, staticData, config = settings) {
  const $input = { all: () => input.map((json) => ({ json })) };
  const $getWorkflowStaticData = (scope) => {
    assert.equal(scope, 'global');
    return staticData;
  };
  const $ = (name) => {
    assert.equal(name, 'Set watch settings');
    return { first: () => ({ json: config }) };
  };
  const fn = new Function('$input', '$getWorkflowStaticData', '$', code);
  return fn($input, $getWorkflowStaticData, $);
}

// First run: every returned card is new, sorted and stored in workflow static data.
const state = {};
let out = runCode([realRows], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 5);
assert.equal(out[0].json.new_count, 5);
assert.equal(out[0].json.updated_count, 0);
assert.equal(out[0].json.removed_count, 0);
assert.equal(out[0].json.subject, 'YGOPRODeck card update: 5 new');
assert.equal(out[0].json.query, 'dark magician');
assert.equal(out[0].json.slackWebhookUrl, settings.slackWebhookUrl);
assert.equal(out[0].json.changes.length, 5);
assert.equal(out[0].json.changes[0].change_type, 'new');
assert.equal(out[0].json.changes[0].source, 'YGOPRODeck cards');
assert.ok(out[0].json.digest.includes('Dark Magician (new)'));
assert.ok(out[0].json.digest.includes('ATK 2500'));
assert.ok(out[0].json.digest.includes('DARK'));
assert.ok(out[0].json.digest.includes('archetype: Dark Magician'));
assert.ok(out[0].json.digest.includes('YGOPRODeck page: https://ygoprodeck.com/card/dark-magician-4003'));
assert.ok(out[0].json.digest.includes('Powered by https://apify.com/benthepythondev/ygoprodeck-cards-scraper'));
assert.equal(Object.keys(state.ygoprodeckCardsSeen).length, 5);
assert.equal(state.ygoprodeckCardsSeen['46986414'].name, 'Dark Magician');
assert.equal(state.ygoprodeckCardsSeen['46986414'].query, 'dark magician');
assert.equal(state.ygoprodeckCardsSeen['46986414'].atk, '2500');
assert.equal(state.ygoprodeckCardsSeen['46986414'].attribute, 'DARK');
assert.equal(state.ygoprodeckCardsSeen['46986414'].typeline, 'Spellcaster, Normal');
assert.equal(state.ygoprodeckCardsSeen['46986414'].frame_type, 'normal');
assert.ok(state.ygoprodeckCardsSeen['46986414'].first_seen);
assert.ok(state.ygoprodeckCardsSeen['46986414'].last_seen);

// Second run with the same rows returns no items, so Slack and Sheets are skipped.
assert.deepEqual(runCode([realRows], state), []);
assert.equal(Object.keys(state.ygoprodeckCardsSeen).length, 5);

// A new card ID appears: only that card is reported.
const newCard = {
  ...baseCard,
  id: 99900001,
  card_images_id: 99900001,
  name: 'Dark Magician Test',
  atk: 2600,
  ygoprodeck_url: 'https://ygoprodeck.com/card/dark-magician-test-999',
  scraped_at: '2026-12-19T08:00:00+00:00',
};
out = runCode([[...realRows, newCard]], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.new_count, 1);
assert.equal(out[0].json.subject, 'YGOPRODeck card update: 1 new');
assert.equal(out[0].json.changes[0].card_id, '99900001');
assert.ok(out[0].json.digest.includes('Dark Magician Test (new)'));

// Changed card fields are reported as updated with the old values.
const updatedCard = {
  ...baseCard,
  atk: 3000,
  level: 8,
  scraped_at: '2026-12-20T08:00:00+00:00',
};
const updatedRows = realRows.map((row) => (row.id === 46986414 ? updatedCard : row));
out = runCode([[...updatedRows, newCard]], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.updated_count, 1);
assert.equal(out[0].json.subject, 'YGOPRODeck card update: 1 updated');
assert.equal(out[0].json.changes[0].change_type, 'updated');
assert.deepEqual(out[0].json.changes[0].changed_fields, ['atk', 'level']);
assert.equal(out[0].json.changes[0].previous.atk, '2500');
assert.ok(out[0].json.digest.includes('updated: atk 2500 -> 3000, level 7 -> 8'));
assert.equal(state.ygoprodeckCardsSeen['46986414'].atk, '3000');

// A card text errata is reported without dumping the full old and new text.
const errataCard = {
  ...updatedCard,
  desc: 'Updated card text.',
  scraped_at: '2026-12-21T08:00:00+00:00',
};
out = runCode([updatedRows.map((row) => (row.id === 46986414 ? errataCard : row)).concat([newCard])], state);
assert.equal(out.length, 1);
assert.deepEqual(out[0].json.changes[0].changed_fields, ['description']);
assert.ok(out[0].json.digest.includes('updated: description changed'));

// Removed cards are reported on a complete result and then reported as new if they return.
const removalState = {};
assert.equal(runCode([[baseCard, girlCard]], removalState)[0].json.count, 2);
out = runCode([[baseCard]], removalState);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.removed_count, 1);
assert.equal(out[0].json.subject, 'YGOPRODeck card update: 1 removed');
assert.equal(out[0].json.changes[0].change_type, 'removed');
assert.equal(out[0].json.changes[0].card_id, '38033121');
assert.ok(out[0].json.digest.includes('Dark Magician Girl (removed)'));
assert.ok(!('38033121' in removalState.ygoprodeckCardsSeen));
out = runCode([[baseCard, girlCard]], removalState);
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.changes[0].card_id, '38033121');
assert.equal(out[0].json.changes[0].change_type, 'new');

// A capped run (rows == maxResults) and an empty run never report removals.
const cappedState = {};
runCode([[baseCard, girlCard]], cappedState);
assert.deepEqual(runCode([[baseCard]], cappedState, { ...settings, maxResults: 1 }), []);
assert.ok('38033121' in cappedState.ygoprodeckCardsSeen);
assert.deepEqual(runCode([[]], cappedState), []);
assert.ok('38033121' in cappedState.ygoprodeckCardsSeen);

// Empty-result markers and malformed rows are ignored.
const markerState = {};
assert.deepEqual(runCode([[{ status: 'no_results' }]], markerState), []);
assert.deepEqual(runCode([[{ id: '', name: 'No id' }, { id: 'x', name: '' }]], markerState), []);
assert.deepEqual(markerState.ygoprodeckCardsSeen || {}, {});

// Local type, attribute and archetype filters apply before dedupe and keep filtered rows in state.
const lightCard = {
  ...baseCard,
  id: 89631139,
  card_images_id: 89631139,
  name: 'Blue-Eyes White Dragon',
  attribute: 'LIGHT',
  archetype: 'Blue-Eyes',
  ygoprodeck_url: 'https://ygoprodeck.com/card/blue-eyes-white-dragon-4007',
  scraped_at: '2026-12-20T08:00:00+00:00',
};
const filterState = {};
out = runCode([[baseCard, girlCard, fusionCard, lightCard]], filterState, { ...settings, typeFilter: 'fusion monster' });
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.changes[0].card_id, '43892408');
assert.deepEqual(Object.keys(filterState.ygoprodeckCardsSeen), ['43892408']);
out = runCode([[baseCard, girlCard, fusionCard]], filterState, { ...settings, typeFilter: 'normal' });
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.changes[0].card_id, '46986414');
assert.equal(out[0].json.removed_count, 0);
assert.ok('43892408' in filterState.ygoprodeckCardsSeen);
out = runCode([[baseCard, girlCard, lightCard]], {}, { ...settings, attributeFilter: 'LIGHT' });
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.changes[0].card_id, '89631139');
assert.deepEqual(runCode([[baseCard, girlCard]], {}, { ...settings, attributeFilter: 'WATER' }), []);
out = runCode([[baseCard, girlCard, lightCard]], {}, { ...settings, archetypeFilter: 'blue-eyes' });
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.changes[0].card_id, '89631139');
out = runCode([[baseCard, girlCard, lightCard]], {}, { ...settings, typeFilter: 'effect', attributeFilter: 'DARK', archetypeFilter: 'dark magician' });
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.changes[0].card_id, '38033121');

// Changing the query does not mark the previous query's cards as removed.
const queryState = {};
runCode([[baseCard, girlCard]], queryState);
assert.deepEqual(runCode([[baseCard]], queryState, { ...settings, query: 'blue eyes' }), []);
assert.ok('38033121' in queryState.ygoprodeckCardsSeen);
assert.equal(queryState.ygoprodeckCardsSeen['46986414'].query, 'dark magician');

// Mixed changes report accurate counts in the subject.
const mixedState = {};
runCode([[baseCard, girlCard]], mixedState);
out = runCode(
  [[{ ...baseCard, atk: 3100 }, girlCard, newCard, lightCard]],
  mixedState,
  { ...settings, maxResults: 5 }
);
assert.equal(out[0].json.count, 3);
assert.equal(out[0].json.new_count, 2);
assert.equal(out[0].json.updated_count, 1);
assert.equal(out[0].json.removed_count, 0);
assert.equal(out[0].json.subject, 'YGOPRODeck card update: 2 new, 1 updated');

console.log('workflow code harness: all checks passed');
