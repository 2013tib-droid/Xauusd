import json,sys,statistics
for i in range(1,6):
    d=json.load(open(f"dc_iqa01_r{i}.json"))
    R=d["records"]; G=d["gc"]
    rec=[r for r in R if r["op"]=="pages" and r["max_calls"]==4]
    starts=[(r["t1"]-r["t0"])/1e6 for r in R if r["op"]=="_start"]
    conns=[r for r in R if r["op"]=="connect"]
    true=[(r["t1"]-r["t0"])/1e6 for r in rec]
    mono=[(r["m1"]-r["m0"])/1e6 for r in rec]
    bad=[r for r in rec if r["outcome"]!="ok"]
    print(f"== r{i} exit={d['exitstatus']} recovery_calls={len(rec)} timeouts={len(bad)} spawn_n={len(starts)} connects={[(round((c['t1']-c['t0'])/1e6),c['outcome']) for c in conns]}")
    if true:
        s=sorted(true); print("   true_ms min/p50/p90/p99/max", round(s[0],1), round(s[len(s)//2],1), round(s[int(.9*(len(s)-1))],1), round(s[int(.99*(len(s)-1))],1), round(s[-1],1), " >140.6:", sum(x>140.625 for x in s), " >150:", sum(x>150 for x in s))
    for r in bad:
        t0,t1=r["t0"],r["t1"]
        g=[(round((b-a)/1e6,1),gen) for a,b,gen in G if a<t1 and b>t0]
        idx=rec.index(r)
        print(f"   TIMEOUT call#{idx} true_ms={(t1-t0)/1e6:.1f} mono_ms={(r['m1']-r['m0'])/1e6:.0f} spawn_in_window={r['spawn']} gc_overlap={g} outcome={r['outcome']}")
    # gc pauses overlapping any recovery call
    ov=[]
    for r in rec:
        for a,b,gen in G:
            if a<r["t1"] and b>r["t0"]: ov.append(((b-a)/1e6,gen,(r["t1"]-r["t0"])/1e6))
    print("   gc_total", len(G), "gen2", sum(1 for *_,g in G if g==2), "max_gc_ms", round(max(((b-a)/1e6 for a,b,_ in G), default=0),1), " gc_overlapping_recovery", [(round(a,1),g,round(t,1)) for a,g,t in ov][:6])
    print("   mono_values", sorted(set(round(x) for x in mono)))
