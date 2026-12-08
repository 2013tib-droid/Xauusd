"""Targeted Java mutation run for the R1 re-audit.

Usage: python mutation_java.py API_JAR SCRATCH_DIR REPO_ROOT
Mutants are written to SCRATCH_DIR only; the repository is never modified.
"""
import subprocess, sys, pathlib, shutil, tempfile
src = (pathlib.Path(sys.argv[3]) / "scripts/JForexHistoryExport.java").read_text()
J, S = sys.argv[1], sys.argv[2]
M = [
 ("J1","IQA-01/02","        if (!\"DEMO\".equals(environment) || !\"2.13.99\".equals(apiVersion) || !path.isAbsolute()","        if (false && !path.isAbsolute()"),
 ("J2","IQA-01","            if (!full && !month) throw new IOException(\"AUTHORIZATION_REQUIRED\");","            "),
 ("J3","IQA-03","                if ((name.endsWith(\".csv\") || name.endsWith(\".csv.part\") || name.endsWith(\".receipt\")\n                        || name.endsWith(\".sealed\")) && !allowed.contains(name)) {","                if (false) {"),
 ("J4","IQA-03","                if (Files.exists(csv)) throw new IOException(\"OUTPUT_COLLISION\");","                "),
 ("J5","IQA-04","            if (unfinished && (Files.exists(marker) || Files.exists(seal) || Files.exists(csv) || Files.exists(part))) {","            if (false) {"),
 ("J6","IQA-03","                Path payload = Files.exists(csv) ? csv : part;\n                verifyRaw(payload, sealed);","                Path payload = csv;"),
 ("J7","IQA-02","        if (Files.exists(plan) && !requested.equals(read(plan))) {","        if (false) {"),
]
probes = {"dev-Desktop": (str(pathlib.Path(sys.argv[3])) + "/scripts/winprep_iqa/DesktopProbe.java","DesktopProbe"),
          "dev-JFHP": (str(pathlib.Path(sys.argv[3])) + "/scripts/hdr2_r1_qa/JForexHistoryProbe.java","JForexHistoryProbe"),
          "independent": (str(pathlib.Path(sys.argv[3])) + "/scripts/winprep_r1_iqa/IndependentDesktopProbe.java","IndependentDesktopProbe")}
for mid, f, old, new in M:
    assert src.count(old) == 1, (mid, src.count(old))
    work = pathlib.Path(tempfile.mkdtemp(dir=S))
    (work/"JForexHistoryExport.java").write_text(src.replace(old,new))
    out = []
    for name,(path,cls) in probes.items():
        cdir = work/("c-"+name); cdir.mkdir()
        c = subprocess.run(["javac","--release","11","-cp",J,"-d",str(cdir),str(work/"JForexHistoryExport.java"),path],capture_output=True,text=True)
        if c.returncode: out.append(f"{name}=COMPILE-ERR"); continue
        r = subprocess.run(["java","-cp",f"{J}:{cdir}",cls,str(work/("o-"+name))],capture_output=True,text=True,timeout=120)
        out.append(f"{name}={'KILLED' if r.returncode else 'survived'}")
    print(mid, f, " ".join(out))
    shutil.rmtree(work)
