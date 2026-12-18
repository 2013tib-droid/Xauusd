// Read-only local viewer for the synthetic Paket C report. Never an admission gate.
const cellIds = ["R0-M5","R0-M15","R1-M5","R1-M15","R2","R3-100","R3-250","R3-500","R3-1000","R3-2000","R4-HOLDOUT"];
const allowedStress = ["base","spread_x1.5","slippage_x2","commission_x1.5","leverage_x0.5","joint"];
const risks = [0.005,0.01,0.02,0.03,0.05,0.07];
const ladderSources = ["R1-M5", "R1-M15"];
const capitalCells = cellIds.filter(id => id.startsWith("R3-"));
const policies = ["fixed", "adaptive"];
const object = v => v !== null && typeof v === "object" && !Array.isArray(v);
const finite = v => typeof v === "number" && Number.isFinite(v);
const hash = v => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
function insist(ok, message) { if (!ok) throw new Error(message); }

// R1 uses compact summaries, not the independent R3 account fixture.
// Older R3-only files remain readable, but partial R1 evidence fails closed.
export function parseLadders(evidence) {
  const present = ladderSources.filter(source => evidence[source]?.synthetic_ladder !== undefined);
  if (present.length === 0) return {rows: [], hashes: {}};
  insist(present.length === ladderSources.length, "Ladder R1 M5/M15 tidak lengkap.");
  const rows = [], hashes = {};
  for (const source of ladderSources) {
    const input = evidence[source];
    const ladder = input.synthetic_ladder;
    insist(hash(input.units_sha256) && object(ladder) &&
      Object.keys(ladder).length === capitalCells.length &&
      capitalCells.every(id => object(ladder[id])), "Identitas atau cakupan ladder R1 tidak sesuai.");
    hashes[source] = input.units_sha256;
    for (const id of capitalCells) {
      const capital = Number(id.slice(3));
      const profiles = capital === 100 ? ["standard", "micro"] : ["standard"];
      insist(Object.keys(ladder[id]).length === profiles.length &&
        profiles.every(profile => Array.isArray(ladder[id][profile])), "Profil ladder R1 tidak sesuai.");
      for (const profile of profiles) {
        const values = ladder[id][profile], seen = new Set();
        insist(values.length === 72, "Ladder R1 harus memiliki 72 baris per profil.");
        for (const value of values) {
          insist(object(value) && allowedStress.includes(value.stress) && risks.includes(value.risk) &&
            policies.includes(value.policy), "Identitas baris ladder R1 tidak sah.");
          const key = JSON.stringify([value.stress, value.risk, value.policy]);
          insist(!seen.has(key), "Baris ladder R1 duplikat.");
          seen.add(key);
          insist(Number.isSafeInteger(value.executed) && value.executed >= 0 &&
            typeof value.censored === "boolean" && finite(value.terminal_equity) &&
            finite(value.max_drawdown_mtm) && value.max_drawdown_mtm >= 0 &&
            ["NOT_EVALUABLE", "INSUFFICIENT_EVIDENCE", "FAILED_TARGET"].includes(value.assessment),
            "Statistik ladder R1 tidak sah.");
          insist((value.executed < 30) === (value.assessment === "NOT_EVALUABLE") &&
            !(value.censored && value.assessment === "FAILED_TARGET"), "Penilaian ladder R1 tidak konsisten.");
          rows.push({source, capital, profile, stress:value.stress, risk:value.risk, policy:value.policy,
            executed:value.executed, opportunities:null, censored:value.censored,
            status:value.assessment === "NOT_EVALUABLE" ? "NOT EVALUABLE" : "RINGKASAN",
            terminal:value.terminal_equity, dd:value.max_drawdown_mtm,
            streak:null, wr:null, expectancy:null, pf:null, assessment:value.assessment});
        }
      }
    }
  }
  return {rows, hashes};
}

export function parseReport(r) {
  insist(object(r) && r.label === "SYNTHETIC" && r.historical_execution === "BLOCKED", "Hanya laporan sintetis Paket C dengan historical_execution BLOCKED.");
  insist(object(r.account_fixture) && r.account_fixture.independent_of_R2 === true &&
    r.account_fixture.bootstrap === "NOT RUN" && hash(r.account_fixture.sha256) && hash(r.digest), "Identitas fixture tidak sesuai.");
  insist(Array.isArray(r.cells) && r.cells.length === cellIds.length && object(r.evidence), "Matriks 11 sel tidak lengkap.");
  const ids = r.cells.map(c => c?.id);
  insist(new Set(ids).size === cellIds.length && cellIds.every(id => ids.includes(id) && object(r.evidence[id])), "Identitas sel tidak sesuai.");
  // Do not accept claims that a cell is READY as admission, even from local JSON.
  insist(r.cells.every(c => c.status === "BLOCKED"), "Viewer ini hanya menerima matriks BLOCKED, bukan klaim kelayakan.");
  const w = r.evidence.R2;
  const candidates = w.parameter_space?.candidate_ids;
  insist(Array.isArray(candidates) && candidates.length === 10 && new Set(candidates).size === 10 &&
    candidates.every(v => typeof v === "string" && v.length <= 100) && Array.isArray(w.windows) && w.windows.length === 8, "Registry 10 kandidat / 8 fold tidak sesuai.");
  insist(typeof r.git_head === "string" && /^[a-f0-9]{40}$/.test(r.git_head), "SHA Git tidak sesuai.");
  const rows = [];
  for (const cell of cellIds.filter(v => v.startsWith("R3-"))) {
    const capital = Number(cell.slice(3));
    const profiles = capital === 100 ? ["standard","micro"] : ["standard"];
    for (const profile of profiles) {
      const pairs = r.evidence[cell][profile]?.pairs;
      insist(Array.isArray(pairs) && pairs.length === 36, "Matriks stress/risiko tidak lengkap.");
      const seen = new Set(), stresses = new Set();
      for (const p of pairs) {
        insist(object(p) && allowedStress.includes(p.stress) && risks.includes(p.risk), "Stress atau risiko tidak sah.");
        const key = JSON.stringify([p.stress,p.risk]);
        insist(!seen.has(key), "Pasangan stress/risiko duplikat.");
        seen.add(key); stresses.add(p.stress);
        for (const policy of ["fixed","adaptive"]) {
          const s = p[policy];
          insist(object(s) && ["EVALUATED","NOT EVALUABLE"].includes(s.status) && typeof s.censored === "boolean" &&
            Number.isSafeInteger(s.executed) && Number.isSafeInteger(s.opportunities) && s.executed >= 0 && s.executed <= s.opportunities &&
            finite(s.terminal_equity) && finite(s.max_drawdown_mtm) && s.max_drawdown_mtm >= 0 &&
            Number.isInteger(s.longest_losing_streak) && s.longest_losing_streak >= 0, "Statistik dasar tidak sah.");
          const evaluable = s.status === "EVALUATED" && !s.censored;
          if (evaluable) insist(finite(s.win_rate) && s.win_rate >= 0 && s.win_rate <= 1 && finite(s.expectancy_usd) &&
            ((s.profit_factor_status === "DEFINED" && finite(s.profit_factor) && s.profit_factor >= 0) ||
              (["UNBOUNDED","UNDEFINED"].includes(s.profit_factor_status) && s.profit_factor === null)), "Statistik evaluasi tidak sah.");
          const assessment = s.status === "NOT EVALUABLE" ? "NOT_EVALUABLE" :
            s.censored || (s.win_rate > .60 && s.expectancy_usd > 0) ? "INSUFFICIENT_EVIDENCE" : "FAILED_TARGET";
          insist(s.assessment === undefined || s.assessment === assessment, "Penilaian fixture tidak konsisten.");
          rows.push({assessment,capital,profile,stress:p.stress,risk:p.risk,policy,status:s.status,censored:s.censored,
            executed:s.executed,opportunities:s.opportunities,terminal:s.terminal_equity,dd:s.max_drawdown_mtm,
            streak:s.longest_losing_streak,wr:evaluable?s.win_rate:null,expectancy:evaluable?s.expectancy_usd:null,
            pf:evaluable?(s.profit_factor ?? s.profit_factor_status):null});
        }
      }
      insist(stresses.size === 6, "Harus ada tepat enam kondisi stress.");
    }
  }
  const ladder = parseLadders(r.evidence);
  return {sha:r.git_head,digest:r.digest,candidates,rows,cells:cellIds,
    ladderRows:ladder.rows, ladderHashes:ladder.hashes};
}
const pct = v => v === null ? "—" : (100*v).toFixed(2)+"%";
const num = v => v === null ? "—" : typeof v === "number" ? v.toFixed(2) : v;

if (typeof document !== "undefined") {
  const $ = id => document.getElementById(id);
  let data;
  const clear = () => { data = undefined; $("result").hidden = true; $("rows").replaceChildren(); $("meta").textContent = ""; $("source-note").textContent = ""; };
  const fill = (select, values) => {
    select.replaceChildren();
    for (const v of values) { const o = document.createElement("option"); o.value = String(v); o.textContent = String(v); select.append(o); }
  };
  function selectedRows() {
    return $("source").value === "R3" ? data.rows : data.ladderRows.filter(r => r.source === $("source").value);
  }
  function sourceChanged() {
    const source = $("source").value;
    $("source-note").textContent = source === "R3"
      ? "R3: fixture akun independen dari R2." + (data.ladderRows.length ? "" : " Ladder R1 tidak tersedia pada laporan ini.")
      : source + ": SHA unit (klaim laporan) " + data.ladderHashes[source] +
        ". Hanya ringkasan; peluang, streak, win rate, expectancy dan PF tidak tersedia.";
    fill($("capital"), [...new Set(selectedRows().map(r => r.capital))]);
    filters();
  }
  function update() {
    const rows = selectedRows().filter(r => String(r.capital) === $("capital").value &&
      r.profile === $("profile").value && r.stress === $("stress").value);
    $("rows").replaceChildren();
    for (const r of rows) {
      const tr = document.createElement("tr");
      for (const v of [pct(r.risk),r.policy,r.status+(r.censored?" / CENSORED":""),r.opportunities === null ? r.executed : r.executed+"/"+r.opportunities,
        num(r.terminal),pct(r.dd),r.streak === null ? "—" : r.streak,pct(r.wr),num(r.expectancy),num(r.pf),r.assessment]) {
        const td = document.createElement("td"); td.textContent = String(v); tr.append(td);
      }
      $("rows").append(tr);
    }
  }
  function filters() {
    const byCapital = selectedRows().filter(r => String(r.capital) === $("capital").value);
    fill($("profile"), [...new Set(byCapital.map(r=>r.profile))]);
    profileChanged();
  }
  function profileChanged() {
    fill($("stress"), [...new Set(selectedRows().filter(r=>String(r.capital)===$("capital").value && r.profile===$("profile").value).map(r=>r.stress))]);
    update();
  }
  $("source").addEventListener("change", sourceChanged);
  $("capital").addEventListener("change", filters);
  $("profile").addEventListener("change", profileChanged);
  $("stress").addEventListener("change", update);
  let revision = 0;
  $("file").addEventListener("change", async () => {
    const request = ++revision; clear(); $("error").textContent = "";
    const f = $("file").files[0]; if (!f) return;
    try {
      insist(f.size <= 4*1024*1024, "Ukuran laporan maksimal 4 MiB.");
      const parsed = parseReport(JSON.parse(await f.text()));
      if (request !== revision) return;
      data = parsed;
      $("meta").textContent = "SHA (klaim laporan): "+data.sha+" · digest (belum diverifikasi): "+data.digest;
      $("candidates").textContent = data.candidates.join(", ");
      fill($("source"), ["R3", ...Object.keys(data.ladderHashes)]); sourceChanged();
      $("result").hidden = false;
    } catch(e) { if (request === revision) { clear(); $("error").textContent = e.message; } }
  });
}
