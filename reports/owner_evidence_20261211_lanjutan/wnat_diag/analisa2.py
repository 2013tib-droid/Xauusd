import json
TICK=15.625
for i in range(6,11):
    d=json.load(open(f"dc_iqa01_r{i}.json")); R=d["records"]
    reqs=[r for r in R if r["op"] in("pages","connect")]
    arr=[r["t"] for r in R if r["op"]=="_reply_arrived"]
    fails=[r for r in R if r["op"]=="_failed"]
    closes=[r for r in R if r["op"]=="_close"]
    rec=[r for r in reqs if r["op"]=="pages" and r["max_calls"]==4]
    # reply arrival latency for ok recovery calls
    lat=[]
    for r in rec:
        a=[t for t in arr if r["t0"]<=t<=r["t1"]]
        if a: lat.append(((a[0]-r["t0"])/1e6, r["outcome"]))
    okl=sorted(x for x,o in lat if o=="ok")
    print(f"== r{i} exit={d['exitstatus']} rec_calls={len(rec)} reply_arrival_ok_ms p50={okl[len(okl)//2]:.1f} p99={okl[int(.99*(len(okl)-1))]:.1f} max={okl[-1]:.1f} n>140.6={sum(x>140.625 for x in okl)}")
    for r in rec:
        if r["outcome"] in ("ok","SDK_STOPPING"): continue
        f=[x for x in fails if r["t0"]<=x["t"]<=r["t1"]]
        a=[t for t in arr if r["t0"]<=t<=r["t1"]+500e6]
        c=[x for x in closes if r["t0"]<=x["t0"]<=r["t1"]]
        idx=rec.index(r)
        print(f"   call#{idx} outcome={r['outcome']} deadline_fired_true_ms={(f[0]['t']-r['t0'])/1e6:.1f} reply_arrived_true_ms={[round((t-r['t0'])/1e6,1) for t in a]} teardown_ms={[round((x['t1']-x['t0'])/1e6,1) for x in c]} total_true_ms={(r['t1']-r['t0'])/1e6:.1f} mono_ms={(r['m1']-r['m0'])/1e6:.0f}")
