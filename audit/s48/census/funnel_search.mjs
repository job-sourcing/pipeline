#!/usr/bin/env node
/**
 * funnel_search.mjs — S48-C PART 2: the census funnel's web-search leg
 * (the S47-E domain_curation.mjs pattern, adapted):
 *   · one z-ai-web-dev-sdk `web_search` per company, ~1 query/company
 *     (the skeleton budget — NO round-2 refinement);
 *   · raw results SAVED AS-IS per query (rewritten after EVERY query —
 *     a killed run keeps everything already searched);
 *   · the SDK is imported by ABSOLUTE path from
 *     /home/z/my-project/node_modules (verified: the jsr repo itself
 *     has no node_modules) — run from any cwd.
 *
 * Usage:
 *   node funnel_search.mjs --query-file q.json --out r.json [--num 8]
 *     query-file: [{"license_no": "...", "query": "..."}, ...]
 *     out:        [{"license_no", "query", "results":
 *                   [{rank,url,name,host_name,snippet}]}]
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
  console.error('usage: node funnel_search.mjs --query-file Q.json --out R.json [--num 8]');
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
  // CHECKPOINT after every query — a killed run loses nothing
  writeFileSync(args.out, JSON.stringify(out, null, 1) + '\n');
  await new Promise(r => setTimeout(r, 400)); // gentle pacing
}
console.error(`wrote ${args.out} (${out.length} query records)`);
