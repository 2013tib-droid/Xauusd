"""Mutan IQA Q1-Q10: tiap mutan diterapkan ke salinan checkout kandidat lalu suite IQA ini dijalankan.

    IQA_CANDIDATE_ROOT=<checkout> python scripts/dqa_r01_closure_iqa/own_mutants.py out.json
"""
import json, shutil, subprocess, sys, os, tempfile
S = os.environ.get("IQA_SCRATCH", "/tmp/dqa-r01-iqa"); SRC = os.environ["IQA_CANDIDATE_ROOT"]
os.makedirs(S, exist_ok=True)
QA = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RP="xauusd/research/replay.py"; EX="xauusd/research/phase03c/execution.py"
M=[
 ("Q1 03B through-stop ignores open", RP, "base = opening if side * (opening - plan.sl) < 0 else plan.sl", "base = plan.sl"),
 ("Q2 03B target on unconfirmed open", RP, "if not timely or position.covered_until != bar.opens_at:\n                continue", "if False:\n                continue"),
 ("Q3 03B target beats stop", RP, "if side * (adverse - plan.sl) <= 0:", "if side * (adverse - plan.sl) <= 0 and side * (favorable - plan.tp) < 0:"),
 ("Q4 03B delayed bar admitted", RP, "bar.available_at - bar.closes_at > timedelta(seconds=self.cfg.max_candle_delay_seconds)", "False"),
 ("Q5 M1 timely ignores ordinary coverage", EX, "                  and p.covered == bar.opens_at)", "                  )"),
 ("Q6 M1 through-stop ignores open", EX, "stop_model = series.open if p.side * (series.open - p.plan.sl) < 0 else p.plan.sl", "stop_model = p.plan.sl"),
 ("Q7 M1 target beats stop", EX, "stop = p.side * (adverse - p.plan.sl) <= 0", "stop = p.side * (adverse - p.plan.sl) <= 0 and not p.side * (favorable - p.plan.tp) >= 0"),
 ("Q8 M1 delayed bar admitted", EX, "if (not bar.valid(1) or bar.available_at != bar.closes_at", "if (not bar.valid(1)"),
 ("Q9 03B stop cursor not checked", RP, "if position.stop_covered_until != bar.opens_at or bar.opens_at >= position.deadline:", "if bar.opens_at >= position.deadline:"),
 ("Q10 M1 stop cursor not checked", EX, "                or p.stop_covered_until != bar.opens_at\n", ""),
]
out=[]
for name, f, old, new in M:
    d=tempfile.mkdtemp(dir=S); shutil.copytree(f"{SRC}/xauusd", f"{d}/xauusd"); shutil.copytree(f"{SRC}/scripts", f"{d}/scripts"); shutil.copytree(f"{SRC}/configs", f"{d}/configs")
    p=f"{d}/{f}"; s=open(p).read(); assert s.count(old)==1, name; open(p,"w").write(s.replace(old,new))
    env=dict(os.environ, IQA_CANDIDATE_ROOT=d, PYTHONTZPATH="", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    r=subprocess.run([sys.executable,"-m","pytest","-q","-p","no:cacheprovider","--import-mode=importlib",f"--rootdir={QA}",
        f"{QA}/scripts/dqa_r01_closure_iqa","-k","not scheduled_reopen and not reopen_paths"],cwd=d,env=env,capture_output=True,text=True)
    last=r.stdout.strip().splitlines()[-1]
    killed = r.returncode==1 and " failed" in last
    out.append({"mutant":name,"file":f,"killed":killed,"summary":last}); print(name, "KILLED" if killed else "SURVIVED", "|", last)
    shutil.rmtree(d)
json.dump(out, open(sys.argv[1],"w"), indent=2)
