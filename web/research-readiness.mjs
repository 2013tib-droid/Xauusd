// Read-only local viewer for the synthetic Paket C report. Never an admission gate.
const cellIds = ["R0-M5","R0-M15","R1-M5","R1-M15","R2","R3-100","R3-250","R3-500","R3-1000","R3-2000","R4-HOLDOUT"];
const allowedStress = ["base","spread_x1.5","slippage_x2","commission_x1.5","leverage_x0.5","joint"];
const risks = [0.005,0.01,0.02,0.03,0.05,0.07];
const object = v => v !== null && typeof v === "object" && !Array.isArray(v);
const finite = v => typeof v === "number" && Number.isFinite(v);
const hash = v => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
function insist(ok, message) { if (!ok) throw new Error(message); }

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
  return {sha:r.git_head,digest:r.digest,candidates,rows,cells:cellIds};
}
const pct = v => v === null ? "—" : (100*v).toFixed(2)+"%";
const num = v => v === null ? "—" : typeof v === "number" ? v.toFixed(2) : v;

if (typeof document !== "undefined") {
  const $ = id => document.getElementById(id);
  let data;
  const clear = () => { data = undefined; $("result").hidden = true; $("rows").replaceChildren(); $("meta").textContent = ""; };
  const fill = (select, values) => {
    select.replaceChildren();
    for (const v of values) { const o = document.createElement("option"); o.value = String(v); o.textContent = String(v); select.append(o); }
  };
  function update() {
    const rows = data.rows.filter(r => String(r.capital) === $("capital").value &&
      r.profile === $("profile").value && r.stress === $("stress").value);
    $("rows").replaceChildren();
    for (const r of rows) {
      const tr = document.createElement("tr");
      for (const v of [pct(r.risk),r.policy,r.status+(r.censored?" / CENSORED":""),r.executed+"/"+r.opportunities,
        num(r.terminal),pct(r.dd),r.streak,pct(r.wr),num(r.expectancy),num(r.pf),r.assessment]) {
        const td = document.createElement("td"); td.textContent = String(v); tr.append(td);
      }
      $("rows").append(tr);
    }
  }
  function filters() {
    const byCapital = data.rows.filter(r => String(r.capital) === $("capital").value);
    fill($("profile"), [...new Set(byCapital.map(r=>r.profile))]);
    profileChanged();
  }
  function profileChanged() {
    fill($("stress"), [...new Set(data.rows.filter(r=>String(r.capital)===$("capital").value && r.profile===$("profile").value).map(r=>r.stress))]);
    update();
  }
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
      fill($("capital"), [...new Set(data.rows.map(r=>r.capital))]); filters();
      $("result").hidden = false;
    } catch(e) { if (request === revision) { clear(); $("error").textContent = e.message; } }
  });
}
