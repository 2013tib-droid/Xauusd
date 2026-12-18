import test from "node:test";
import assert from "node:assert/strict";
import {parseReport} from "../web/research-readiness.mjs";
const ids = ["R0-M5","R0-M15","R1-M5","R1-M15","R2","R3-100","R3-250","R3-500","R3-1000","R3-2000","R4-HOLDOUT"];
function fixture() {
  const r = {label:"SYNTHETIC",historical_execution:"BLOCKED",git_head:"a".repeat(40),digest:"a".repeat(64),
    account_fixture:{independent_of_R2:true,bootstrap:"NOT RUN",sha256:"b".repeat(64)},cells:ids.map(id=>({id,status:"BLOCKED"})),evidence:{}};
  for (const id of ids) r.evidence[id]={};
  r.evidence.R2={parameter_space:{candidate_ids:Array.from({length:10},(_,i)=>"S"+i)},windows:Array(8).fill({})};
  const stats={status:"EVALUATED",censored:false,executed:40,opportunities:40,terminal_equity:90,max_drawdown_mtm:.1,longest_losing_streak:4,win_rate:.4,expectancy_usd:-.25,profit_factor:.7,profit_factor_status:"DEFINED"};
  for (const id of ids.filter(i=>i.startsWith("R3-"))) for (const p of id==="R3-100"?["standard","micro"]:["standard"]) {
    r.evidence[id][p]={pairs:Array.from({length:6},(_,i)=>i).flatMap(i=>[.005,.01,.02,.03,.05,.07].map(risk=>({stress:["base","spread_x1.5","slippage_x2","commission_x1.5","leverage_x0.5","joint"][i],risk,fixed:{...stats},adaptive:{...stats}})))};
  }
  return r;
}
test("complete local fixture has 432 comparable rows",()=>assert.equal(parseReport(fixture()).rows.length,432));
test("reject real or authorized claims",()=>{ const f=fixture(); f.label="HISTORICAL"; assert.throws(()=>parseReport(f)); f.label="SYNTHETIC";f.cells[0].status="READY";assert.throws(()=>parseReport(f)); });
test("reject incomplete or duplicate stress cells",()=>{const f=fixture();f.evidence["R3-100"].micro.pairs[1]=f.evidence["R3-100"].micro.pairs[0];assert.throws(()=>parseReport(f));});
test("censored and insufficient sample suppress selection statistics",()=>{const f=fixture(),p=f.evidence["R3-100"].standard.pairs[0];p.fixed.censored=true;p.adaptive.status="NOT EVALUABLE";const rows=parseReport(f).rows;assert.equal(rows[0].wr,null);assert.equal(rows[1].pf,null);});
test("reject NaN and malformed identity",()=>{const f=fixture();f.evidence["R3-100"].standard.pairs[0].fixed.terminal_equity=NaN;assert.throws(()=>parseReport(f));f.git_head="bad";assert.throws(()=>parseReport(f));});

test("fixture assessment cannot promote a failed target", () => {
  const f = fixture();
  const stats = f.evidence["R3-100"].standard.pairs[0].fixed;
  assert.equal(parseReport(f).rows[0].assessment, "FAILED_TARGET");
  stats.assessment = "INSUFFICIENT_EVIDENCE";
  assert.throws(() => parseReport(f), /Penilaian/);
  stats.win_rate = .61;
  stats.expectancy_usd = .1;
  assert.equal(parseReport(f).rows[0].assessment, "INSUFFICIENT_EVIDENCE");
});
