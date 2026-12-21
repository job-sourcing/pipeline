#!/usr/bin/env node
/**
 * domain_curation.mjs — S47-E census bridge Phase 1, the bounded
 * domain-discovery driver (F8: "a manual/LLM-assisted domain curation;
 * automation deferred").
 *
 * NOT part of build_census_phase1.py's deterministic re-run: this is
 * the network step (z-ai-web-dev-sdk web_search — the WebSearch
 * capability), capped at ~2-3 queries per company per the task budget.
 *
 * Usage:
 *   node domain_curation.mjs --query-file q1.json --out r1.json [--num 8]
 *
 *   query-file: [{"license_no": "...", "query": "..."}, ...]
 *   out:        [{"license_no": "...", "query": "...",
 *                 "results": [{url, name, snippet, host_name, rank}]}]
 *
 * Raw results are SAVED AS-IS (the evidence trail); the judgment call
 * (which result is the company's own site vs a directory page) is the
 * reviewing agent's — recorded in cslb_domains_50.json.
 */
import { readFileSync, writeFileSync } from 'node:fs';

function parseArgs(argv) {
  const a = { num: 8 };
  for (let i = 2; i < argv.length; i += 2) {
    a[argv[i].replace(/^--/, '')] = argv[i + 1];
  }
  a.num = parseInt(a.num, 10) || 8;
  return a;
}

const args = parseArgs(process.argv);
if (!args['query-file'] || !args.out) {
  console.error('usage: node domain_curation.mjs --query-file Q.json --out R.json [--num 8]');
  process.exit(2);
}

const queries = JSON.parse(readFileSync(args['query-file'], 'utf8'));
const ZAI = (await import('/home/z/my-project/node_modules/z-ai-web-dev-sdk/dist/index.js')).default;

const out = [];
for (const q of queries) {
  try {
    const results = await ZAI.create().then(z => z.functions.invoke('web_search', { query: q.query, num: args.num }));
    out.push({
      license_no: q.license_no,
      query: q.query,
      results: results.map(r => ({
        rank: r.rank, url: r.url, name: r.name,
        host_name: r.host_name, snippet: (r.snippet || '').slice(0, 220),
      })),
    });
    const top = results[0];
    console.error(`[ok] ${q.license_no}: ${results.length} results; top: ${top ? top.host_name : 'none'}`);
  } catch (e) {
    out.push({ license_no: q.license_no, query: q.query, results: [], error: String(e.message || e) });
    console.error(`[ERR] ${q.license_no}: ${e.message}`);
  }
  await new Promise(r => setTimeout(r, 400)); // gentle pacing
}
writeFileSync(args.out, JSON.stringify(out, null, 1) + '\n');
console.error(`wrote ${args.out} (${out.length} query records)`);
