// Uji dashboard riset Paket J (#127) dengan fixture sintetis: laporan Paket C asli (opsional) dan
// alur UI lewat DOM tiruan minimal. Tidak ada data pasar, jaringan atau peramban.
//
//   node --test tests/research-readiness-ui.test.mjs
//   PAKET_C_JSON=paket-c.json node --test tests/research-readiness-ui.test.mjs   # + laporan asli
//
// Laporan asli dibuat dengan `python -m xauusd.riset.paket_c > paket-c.json` (±2–3 menit).
import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";

const ids = ["R0-M5","R0-M15","R1-M5","R1-M15","R2","R3-100","R3-250","R3-500","R3-1000","R3-2000","R4-HOLDOUT"];
const stresses = ["base","spread_x1.5","slippage_x2","commission_x1.5","leverage_x0.5","joint"];
const risks = [.005,.01,.02,.03,.05,.07];
// Kandidat dari taksonomi beku Paket F (xauusd/research/discovery.py): S01..S05 × M5/M15.
const planned = ["S01","S02","S03","S04","S05"].flatMap(s => ["M5","M15"].map(tf => `${s}-${tf}`)).sort();

function fixture() {
  const r = {label:"SYNTHETIC",historical_execution:"BLOCKED",git_head:"c".repeat(40),digest:"d".repeat(64),
    account_fixture:{independent_of_R2:true,bootstrap:"NOT RUN",sha256:"e".repeat(64)},
    cells:ids.map(id=>({id,status:"BLOCKED"})),evidence:Object.fromEntries(ids.map(id=>[id,{}]))};
  r.evidence.R2 = {parameter_space:{candidate_ids:[...planned]},windows:Array(8).fill({})};
  const stats = (k) => ({status:"EVALUATED",censored:false,executed:30+k,opportunities:40,terminal_equity:90+k,
    max_drawdown_mtm:.1,longest_losing_streak:4,win_rate:.4,expectancy_usd:-.25,profit_factor:.7,profit_factor_status:"DEFINED"});
  for (const id of ids.filter(i=>i.startsWith("R3-")))
    for (const p of id==="R3-100"?["standard","micro"]:["standard"])
      r.evidence[id][p] = {pairs:stresses.flatMap(stress=>risks.map((risk,k)=>({stress,risk,fixed:stats(k),adaptive:stats(k)})))};
  return r;
}

// --- DOM tiruan: cukup untuk research-readiness.mjs, bukan peramban ---
class El {
  constructor(id) { this.id = id; this.children = []; this.listeners = {}; this.hidden = id === "result";
    this.textContent = ""; this.value = ""; this.files = []; }
  append(...c) { this.children.push(...c); if (this.children.length && !this.value && c[0].value !== undefined) this.value = this.children[0].value; }
  replaceChildren(...c) { this.children = []; this.value = ""; if (c.length) this.append(...c); }
  addEventListener(t, f) { this.listeners[t] = f; }
  async fire(t) { await this.listeners[t]?.(); }
}
const els = Object.fromEntries(["file","error","result","meta","candidates","source","source-note","capital","profile","stress","rows"].map(i=>[i,new El(i)]));
globalThis.document = {getElementById: id => els[id], createElement: () => new El(undefined)};
const {parseReport} = await import("../web/research-readiness.mjs");
const fileOf = (obj, size) => { const text = typeof obj === "string" ? obj : JSON.stringify(obj);
  return {size: size ?? text.length, text: async () => text}; };
async function load(obj, size) { els.file.files = [fileOf(obj, size)]; await els.file.fire("change"); }
const cells = () => els.rows.children.map(tr => tr.children.map(td => td.textContent));
const options = s => els[s].children.map(o => o.value);

test("UI: laporan sah menampilkan 12 baris (6 risiko × fixed/adaptive) per pilihan", async () => {
  await load(fixture());
  assert.equal(els.error.textContent, "");
  assert.equal(els.result.hidden, false);
  assert.deepEqual(options("capital"), ["100","250","500","1000","2000"]);
  assert.deepEqual(options("profile"), ["standard","micro"]);
  assert.deepEqual(options("stress"), stresses);
  assert.equal(els.rows.children.length, 12);
  assert.deepEqual(cells()[0].slice(0,4), ["0.50%","fixed","EVALUATED","30/40"]);
  assert.match(els.meta.textContent, /klaim laporan/);
  assert.equal(els.candidates.textContent, planned.join(", "));
});

test("UI: ganti modal memperbarui profil, kondisi biaya dan tabel", async () => {
  await load(fixture());
  els.capital.value = "500"; await els.capital.fire("change");
  assert.deepEqual(options("profile"), ["standard"]);
  els.stress.value = "joint"; await els.stress.fire("change");
  assert.equal(els.rows.children.length, 12);
  assert.ok(cells().every(r => ["fixed","adaptive"].includes(r[1])));
});

test("UI: statistik tersensor/tidak terevaluasi tampil sebagai —", async () => {
  const f = fixture(); const p = f.evidence["R3-100"].standard.pairs[0];
  p.fixed.censored = true; p.adaptive.status = "NOT EVALUABLE";
  await load(f);
  const [fixed, adaptive] = cells();
  assert.equal(fixed[10], "INSUFFICIENT_EVIDENCE");
  assert.equal(adaptive[10], "NOT_EVALUABLE");
  assert.equal(fixed[2], "EVALUATED / CENSORED");
  assert.deepEqual([fixed[7], fixed[8], fixed[9]], ["—","—","—"]);
  assert.deepEqual([adaptive[7], adaptive[8], adaptive[9]], ["—","—","—"]);
});

test("UI: klaim READY, label historis, JSON rusak dan berkas >4 MiB ditolak; hasil lama dibersihkan", async () => {
  const ready = fixture(); ready.cells[4].status = "READY";
  const hist = fixture(); hist.label = "HISTORICAL";
  for (const [bad, size, msg] of [[ready, undefined, /BLOCKED/], [hist, undefined, /sintetis/],
                                  ["{bukan json", undefined, /JSON|Unexpected|Expected/], [fixture(), 4*1024*1024+1, /4 MiB/]]) {
    await load(fixture());
    assert.equal(els.result.hidden, false);
    await load(bad, size);
    assert.match(els.error.textContent, msg);
    assert.equal(els.result.hidden, true);
    assert.equal(els.rows.children.length, 0);
    assert.equal(els.meta.textContent, "");
  }
});

test("UI: dua berkas dipilih cepat — hanya yang terakhir ditampilkan", async () => {
  let release; const slow = {size: 10, text: () => new Promise(r => { release = r; })};
  els.file.files = [slow]; const first = els.file.fire("change");
  const f = fixture(); f.git_head = "f".repeat(40);
  await load(f);
  release(JSON.stringify(fixture())); await first;
  assert.match(els.meta.textContent, /f{40}/);
});

test("laporan Paket C asli (PAKET_C_JSON) terbaca utuh dan konsisten dengan Paket F", {skip: !process.env.PAKET_C_JSON}, async () => {
  const raw = readFileSync(process.env.PAKET_C_JSON);
  const report = JSON.parse(raw.toString("utf8"));
  assert.equal(report.evidence["R4-HOLDOUT"].denied, "FINAL_HOLDOUT_LOCKED");
  if (process.env.GITHUB_SHA) assert.equal(report.git_head, process.env.GITHUB_SHA);
  const parsed = parseReport(report);
  assert.equal(parsed.rows.length, 432);
  assert.equal(parsed.ladderRows.length, 864);
  assert.deepEqual(Object.keys(parsed.ladderHashes), ["R1-M5", "R1-M15"]);
  assert.deepEqual([...parsed.candidates].sort(), planned);
  for (const r of parsed.rows) if (r.censored || r.status !== "EVALUATED") assert.equal(r.wr, null);
  await load(raw.toString("utf8"), raw.length);
  assert.equal(els.error.textContent, "");
  assert.equal(els.rows.children.length, 12);
  assert.equal(els.meta.textContent.includes(report.git_head), true);
  assert.ok(els.meta.textContent.includes(report.digest));
  let displayed = 0;
  for (const capital of options("capital")) {
    els.capital.value = capital;
    await els.capital.fire("change");
    for (const profile of options("profile")) {
      els.profile.value = profile;
      await els.profile.fire("change");
      const pairs = report.evidence["R3-" + capital][profile].pairs;
      assert.deepEqual(options("stress").sort(), [...stresses].sort());
      for (const stress of options("stress")) {
        els.stress.value = stress;
        await els.stress.fire("change");
        const expected = pairs.filter(p => p.stress === stress)
          .flatMap(p => ["fixed", "adaptive"].map(policy => {
            const s = p[policy];
            const masked = s.censored || s.status !== "EVALUATED";
            return [(100*p.risk).toFixed(2)+"%", policy, s.executed+"/"+s.opportunities,
              s.terminal_equity.toFixed(2), ...(masked ? ["—","—","—"] :
                [(100*s.win_rate).toFixed(2)+"%", s.expectancy_usd.toFixed(2),
                 s.profit_factor?.toFixed(2) ?? s.profit_factor_status]), s.assessment];
          }));
        assert.deepEqual(cells().map(r => [r[0], r[1], r[3], r[4], ...r.slice(7,10),r[10]]), expected);
        displayed += expected.length;
      }
    }
  }
  assert.equal(displayed, 432);
});

function withLadders() {
  const report = fixture();
  for (const [source, executed, digest] of [["R1-M5", 7, "1"], ["R1-M15", 11, "2"]]) {
    const synthetic_ladder = {};
    for (const id of ids.filter(i => i.startsWith("R3-"))) {
      synthetic_ladder[id] = {};
      for (const [profile, data] of Object.entries(report.evidence[id])) {
        synthetic_ladder[id][profile] = data.pairs.flatMap(p => ["fixed", "adaptive"].map(policy => ({
          stress:p.stress, risk:p.risk, policy, executed, censored:false,
          assessment:"NOT_EVALUABLE", max_drawdown_mtm:.05, terminal_equity:92
        })));
      }
    }
    report.evidence[source] = {units_sha256:digest.repeat(64), synthetic_ladder};
  }
  return report;
}

test("R1: dua ladder lengkap, masing-masing 432 baris terpisah dari R3", () => {
  const parsed = parseReport(withLadders());
  assert.equal(parsed.rows.length, 432);
  assert.equal(parsed.ladderRows.length, 864);
  assert.equal(parsed.ladderRows.filter(r => r.source === "R1-M5").length, 432);
  assert.equal(parsed.ladderRows.filter(r => r.source === "R1-M15").length, 432);
  assert.ok(parsed.ladderRows.every(r => r.opportunities === null && r.wr === null &&
    r.pf === null && r.expectancy === null && r.streak === null));
});

test("R1: tolak sumber parsial, hash salah, profil ekstra, baris duplikat, angka invalid dan penilaian palsu", () => {
  const mutate = [
    f => delete f.evidence["R1-M5"].synthetic_ladder,
    f => f.evidence["R1-M5"].units_sha256 = "invalid",
    f => f.evidence["R1-M5"].synthetic_ladder["R3-250"].micro = [],
    f => { const a = f.evidence["R1-M5"].synthetic_ladder["R3-100"].standard; a[1] = a[0]; },
    f => f.evidence["R1-M5"].synthetic_ladder["R3-100"].standard[0].executed = -1,
    f => f.evidence["R1-M5"].synthetic_ladder["R3-100"].standard[0].assessment = "FAILED_TARGET",
    f => f.evidence["R1-M5"].synthetic_ladder["R3-100"].standard[0].terminal_equity = Infinity,
    f => delete f.evidence["R1-M15"].synthetic_ladder["R3-2000"],
  ];
  for (const change of mutate) {
    const bad = withLadders(); change(bad);
    assert.throws(() => parseReport(bad), /R1/);
  }
});

test("UI: R1 M5 dan M15 dapat dipilih tanpa mencampur R3 atau mengarang metrik", async () => {
  await load(withLadders());
  assert.deepEqual(options("source"), ["R3", "R1-M5", "R1-M15"]);
  assert.equal(cells()[0][3], "30/40");
  for (const [source, count, digest] of [["R1-M5", "7", "1"], ["R1-M15", "11", "2"]]) {
    els.source.value = source; await els.source.fire("change");
    assert.match(els["source-note"].textContent, new RegExp(digest.repeat(64)));
    assert.equal(cells().length, 12);
    assert.ok(cells().every(r => r[3] === count && r[10] === "NOT_EVALUABLE"));
    assert.deepEqual(cells()[0].slice(6,10), ["—", "—", "—", "—"]);
    els.capital.value = "2000"; await els.capital.fire("change");
    assert.deepEqual(options("profile"), ["standard"]);
    els.stress.value = "joint"; await els.stress.fire("change");
    assert.equal(cells().length, 12);
  }
  els.source.value = "R3"; await els.source.fire("change");
  assert.equal(cells()[0][3], "30/40");
  await load(fixture());
  assert.deepEqual(options("source"), ["R3"]);
  assert.match(els["source-note"].textContent, /tidak tersedia/);
  const bad = withLadders(); delete bad.evidence["R1-M5"].synthetic_ladder;
  await load(bad);
  assert.equal(els.result.hidden, true);
  assert.equal(els["source-note"].textContent, "");
  assert.equal(cells().length, 0);
});
