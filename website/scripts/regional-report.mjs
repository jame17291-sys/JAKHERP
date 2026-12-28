// Run locally with the Countries.csv export from Search Console. No uploads.
import { readFileSync } from 'node:fs';
import { parseArgs } from 'node:util';
const {positionals:[file]} = parseArgs({allowPositionals:true});
if (!file) throw Error('Pass the Search Console Countries.csv export in English');
const lines = readFileSync(file,'utf8').replace(/^\uFEFF/,'').trim().split(/\r?\n/);
if (!/^Country,Clicks,Impressions,/.test(lines.shift())) throw Error('Expected Country,Clicks,Impressions columns');
const focus = new Set(['United Arab Emirates','Saudi Arabia','Bahrain','Kuwait','Oman','Qatar','Jordan','Lebanon','Iraq','Yemen','Palestine','Palestinian Territories','Syria','Israel','Iran','Turkey','Türkiye','Cyprus']);
const totals = new Map();
for (const line of lines) {
  const row = /^("(?:[^"]|"")*"|[^,]+),("[0-9,]+"|\d+),("[0-9,]+"|\d+),/.exec(line);
  if (!row) throw Error('Invalid export row');
  const country = row[1].replaceAll('"','');
  const group = country === 'Egypt' ? 'Egypt' : focus.has(country) ? 'Middle East excluding Egypt' : 'Other / unknown';
  const stats = totals.get(group) || {clicks:0, impressions:0};
  stats.clicks += Number(row[2].replace(/[",]/g,''));
  stats.impressions += Number(row[3].replace(/[",]/g,''));
  totals.set(group,stats);
}
console.table(Object.fromEntries(totals));
