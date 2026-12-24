"""ZARC: portable, zero-fee scientific task capsules (prototype)."""
import argparse
import base64
import csv
import hashlib
import importlib.util
import json
import math
import random
import statistics
import sys
import zipfile
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

VERSION = "0.1.0"

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def write(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_bytes(canonical(obj))
    temp.replace(path)

def manifest_check(m):
    body = {k:v for k,v in m.items() if k != "run_id"}
    if m["run_id"] != digest(canonical(body)):
        raise ValueError("manifest checksum mismatch")
    ids = [t["id"] for t in m["tasks"]]
    if len(set(ids)) != len(ids) or not ids:
        raise ValueError("invalid task IDs")
    return {t["id"]:t for t in m["tasks"]}

def compile_project(config_path, source_path, output, partitions):
    config = read(config_path)
    source = Path(source_path).read_bytes()
    worker = Path(__file__).read_bytes()
    groups = config["groups"]
    if not groups or partitions < 1:
        raise ValueError("positive partitions and nonempty groups required")
    tasks = []
    seen = set()
    for g in groups:
        name, n = g["name"], g["repetitions"]
        if not isinstance(name,str) or not name or name in seen or type(n) is not int or n < 1:
            raise ValueError("invalid group")
        seen.add(name)
        for rep in range(n):
            task = {"id":f"T{len(tasks)+1:08d}", "group":name, "rep":rep,
                    "params":g.get("params",{}), "weight":float(g.get("weight",1))}
            if not math.isfinite(task["weight"]) or task["weight"] <= 0:
                raise ValueError("weight must be positive")
            task["seed"] = int(digest(canonical([config["seed"],name,rep]))[:16],16)
            tasks.append(task)
    if partitions > len(tasks):
        raise ValueError("partitions exceed task count")
    m = {"schema":1,"version":VERSION,"project":config["project"],
         "source_sha":digest(source),"worker_sha":digest(worker),"tasks":tasks}
    m["run_id"] = digest(canonical(m))
    out = Path(output)
    if out.exists() and any(out.iterdir()):
        raise ValueError("use an empty output directory")
    out.mkdir(parents=True,exist_ok=True)
    write(out/"manifest.json",m)
    for k in range(partitions):
        name = f"capsule_{k+1:03d}"
        path = out/(name+".zip")
        with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
            for fn,data in {"manifest.json":canonical(m),"assignment.json":canonical([t["id"] for t in tasks[k::partitions]]),
                            "experiment.py":source,"zarc.py":worker}.items():
                z.writestr(fn,data)
        payload = base64.b64encode(path.read_bytes()).decode("ascii")
        code = ("import base64, pathlib, subprocess, sys\n"
                "p = pathlib.Path('"+name+".zip')\n"
                "p.write_bytes(base64.b64decode("+repr(payload)+"))\n"
                "import zipfile\n"
                "d = pathlib.Path('"+name+"'); d.mkdir(exist_ok=True)\n"
                "with zipfile.ZipFile(p) as z:\n"
                "    for f in ('manifest.json','assignment.json','experiment.py','zarc.py'):\n"
                "        (d/f).write_bytes(z.read(f))\n"
                "subprocess.run([sys.executable, str(d/'zarc.py'), 'run', str(d)], check=True)\n"
                "print('Result archive:', d/'results.zip')\n")
        nb = {"nbformat":4,"nbformat_minor":5,"metadata":{"kernelspec":{"name":"python3","language":"python","display_name":"Python 3"}},
              "cells":[{"cell_type":"markdown","id":"intro","metadata":{},"source":["# ZARC capsule\n","Run manually on an authorized runtime. Download results.zip after completion."]},
                       {"cell_type":"code","id":"run","metadata":{},"execution_count":None,"outputs":[],"source":code.splitlines(True)}]}
        write(out/(name+".ipynb"),nb)
    return m

def result_check(row, tasks, run_id):
    body = {k:v for k,v in row.items() if k != "sha256"}
    if row["sha256"] != digest(canonical(body)):
        raise ValueError("result checksum mismatch")
    task = tasks[row["id"]]
    if row["run_id"] != run_id or row["seed"] != task["seed"] or row["group"] != task["group"]:
        raise ValueError("result identity mismatch")
    if type(row["value"]) not in (int,float) or not math.isfinite(row["value"]):
        raise ValueError("invalid numeric result")
    return row

def execute_one(args):
    folder, m, task = args
    spec = importlib.util.spec_from_file_location("zarc_experiment",folder/"experiment.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    value = mod.run(task)
    if type(value) not in (int,float) or not math.isfinite(value):
        raise ValueError("experiment must return a finite Python int or float")
    row = {"run_id":m["run_id"],"id":task["id"],"group":task["group"],"seed":task["seed"],"value":value}
    row["sha256"] = digest(canonical(row))
    write(folder/"checkpoints"/(task["id"]+".json"),row)
    return row

def run_capsule(folder, workers=1, limit=None):
    folder = Path(folder)
    m = read(folder/"manifest.json")
    tasks = manifest_check(m)
    if digest((folder/"experiment.py").read_bytes()) != m["source_sha"] or digest(Path(__file__).read_bytes()) != m["worker_sha"]:
        raise ValueError("code checksum mismatch")
    assigned = read(folder/"assignment.json")
    if len(set(assigned)) != len(assigned) or not set(assigned)<=set(tasks):
        raise ValueError("invalid assignment")
    rows, pending = {}, []
    for i in assigned:
        p = folder/"checkpoints"/(i+".json")
        if p.exists():
            row = result_check(read(p),tasks,m["run_id"])
            if row["id"] != i:
                raise ValueError("checkpoint identity mismatch")
            rows[i] = row
        else:
            pending.append(tasks[i])
    todo = pending if limit is None else pending[:limit]
    if workers < 1 or (limit is not None and limit < 0):
        raise ValueError("invalid workers or limit")
    if workers == 1:
        for t in todo:
            row = execute_one((folder,m,t)); rows[row["id"]] = row
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for row in pool.map(execute_one,[(folder,m,t) for t in todo]):
                rows[row["id"]] = row
    with zipfile.ZipFile(folder/"results.zip","w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("results.json",canonical(list(rows.values())))
    return {"executed":len(todo),"completed":len(rows),"assigned":len(assigned)}

def collect(manifest, archives):
    m = read(manifest); tasks = manifest_check(m); rows = {}
    for archive in archives:
        with zipfile.ZipFile(archive) as z:
            info = z.getinfo("results.json")
            if info.file_size > 64*1024*1024:
                raise ValueError("result archive exceeds size limit")
            batch = json.loads(z.read(info))
        for row in batch:
            result_check(row,tasks,m["run_id"])
            old = rows.get(row["id"])
            if old is not None and old != row:
                raise ValueError("conflicting duplicate: "+row["id"])
            rows[row["id"]] = row
    return m, tasks, rows

def report(manifest, archives, output):
    m,tasks,rows = collect(manifest,archives)
    groups = {}
    for i,t in tasks.items():
        g = groups.setdefault(t["group"],{"planned":0,"completed":0})
        g["planned"] += 1
        g["completed"] += int(i in rows)
    for g in groups.values():
        g["coverage"] = g["completed"]/g["planned"]
    missing = sorted(set(tasks)-set(rows))
    summary = {"run_id":m["run_id"],"planned":len(tasks),"completed":len(rows),"missing":missing,
               "coverage_min":min(g["coverage"] for g in groups.values()),"groups":groups,
               "complete_mean":statistics.mean(r["value"] for r in rows.values()) if not missing else None,
               "observed_mean_descriptive":statistics.mean(r["value"] for r in rows.values()) if rows else None}
    out = Path(output); out.mkdir(parents=True,exist_ok=True); write(out/"report.json",summary)
    with (out/"results.csv").open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=["id","group","seed","value","run_id","sha256"])
        writer.writeheader(); writer.writerows(rows[i] for i in sorted(rows))
    return summary

def priority(weight, coverage, probability, duration, recovery=0, transfer=0, lam=1):
    values = (weight,coverage,probability,duration,recovery,transfer,lam)
    if not all(math.isfinite(x) for x in values) or not (weight>0 and 0<=coverage<=1 and 0<=probability<=1 and duration>0 and min(recovery,transfer,lam)>=0):
        raise ValueError("invalid priority inputs")
    return weight*(1+lam*(1-coverage))*probability/(duration+(1-probability)*recovery+transfer)

def audit_plan(manifest, archives, size, seed):
    m,tasks,rows = collect(manifest,archives)
    missing = sorted(set(tasks)-set(rows))
    if not 1<=size<=len(missing):
        raise ValueError("invalid audit size")
    return {"run_id":m["run_id"],"initial_ids":sorted(rows),"initial_sha":digest(canonical(rows)),
            "missing_count":len(missing),"sample":sorted(random.Random(seed).sample(missing,size)),"seed":seed}

def audit_estimate(manifest, archives, plan):
    m,tasks,rows = collect(manifest,archives)
    initial = plan["initial_ids"]; sample = plan["sample"]
    if len(set(initial))!=len(initial) or len(set(sample))!=len(sample) or set(initial)&set(sample) or not set(initial+sample)<=set(rows):
        raise ValueError("incomplete or invalid audit")
    missing = sorted(set(tasks)-set(initial))
    M, n = len(missing),len(sample)
    if (m["run_id"]!=plan["run_id"] or M!=plan["missing_count"] or not 1<=n<=M
        or digest(canonical({i:rows[i] for i in initial}))!=plan["initial_sha"]
        or sorted(random.Random(plan["seed"]).sample(missing,n))!=sample):
        raise ValueError("audit plan mismatch")
    y = [rows[i]["value"] for i in sample]
    N = len(tasks)
    mean = (sum(rows[i]["value"] for i in initial)+M*statistics.mean(y))/N
    variance = 0.0 if n==M else ((M/N)**2*(1-n/M)*statistics.variance(y)/n if n>1 else None)
    return {"estimate":mean,"design_variance":variance,"audit_size":n,"initial_missing":M}

def plan_tasks(manifest, archives, resources_path, lam=1):
    m,tasks,rows = collect(manifest,archives)
    resources = read(resources_path)
    eligible = {}
    for r in resources:
        if r.get("authorized") is not True or r.get("fee") != 0:
            continue
        name, capacity = r["name"], r["capacity"]
        if name in eligible or type(capacity) is not int or capacity<0:
            raise ValueError("invalid resource name or capacity")
        priority(1,0,r["probability"],r["duration"],r.get("recovery",0),r.get("transfer",0),lam)
        eligible[name] = dict(r, remaining=capacity)
    planned, covered = {}, {}
    for i,t in tasks.items():
        g=t["group"]; planned[g]=planned.get(g,0)+1; covered[g]=covered.get(g,0)+int(i in rows)
    # This greedy advisory plan updates projected coverage, not observed coverage.
    remaining = set(tasks)-set(rows); assignments={name:[] for name in eligible}
    while remaining and any(r["remaining"] and r["probability"]>0 for r in eligible.values()):
        best = None
        for i in sorted(remaining):
            t=tasks[i]; g=t["group"]
            for name,r in sorted(eligible.items()):
                if not r["remaining"] or r["probability"]<=0:
                    continue
                q=priority(t["weight"],covered[g]/planned[g],r["probability"],r["duration"],r.get("recovery",0),r.get("transfer",0),lam)
                if best is None or q>best[0]:
                    best=(q,i,name)
        if best is None:
            break
        _,i,name=best
        assignments[name].append(i); remaining.remove(i)
        eligible[name]["remaining"]-=1; covered[tasks[i]["group"]]+=1
    return {"run_id":m["run_id"],"assignments":assignments,"unassigned":sorted(remaining),
            "projected_coverage":{g:covered[g]/n for g,n in planned.items()}}

def reassign(capsule, selection, output, resource=None):
    """Export a new trusted capsule from the frozen audit or advisory plan."""
    plan=read(selection)
    with zipfile.ZipFile(capsule) as z:
        data={f:z.read(f) for f in ("manifest.json","experiment.py","zarc.py")}
    m=json.loads(data["manifest.json"]); tasks=manifest_check(m)
    if plan["run_id"]!=m["run_id"] or digest(data["experiment.py"])!=m["source_sha"] or digest(data["zarc.py"])!=m["worker_sha"]:
        raise ValueError("capsule or plan mismatch")
    ids=plan["sample"] if resource is None else plan["assignments"][resource]
    if not ids or len(ids)!=len(set(ids)) or not set(ids)<=set(tasks):
        raise ValueError("invalid reassignment")
    data["assignment.json"]=canonical(ids)
    with zipfile.ZipFile(output,"x",zipfile.ZIP_DEFLATED) as z:
        for f,b in data.items(): z.writestr(f,b)
    return {"assigned":len(ids),"run_id":m["run_id"]}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="cmd",required=True)
    p=sub.add_parser("prepare"); p.add_argument("config"); p.add_argument("source"); p.add_argument("output"); p.add_argument("--partitions",type=int,default=3)
    p=sub.add_parser("run"); p.add_argument("folder"); p.add_argument("--workers",type=int,default=1); p.add_argument("--limit",type=int)
    p=sub.add_parser("collect"); p.add_argument("manifest"); p.add_argument("output"); p.add_argument("archives",nargs="+")
    p=sub.add_parser("audit-plan"); p.add_argument("manifest"); p.add_argument("output"); p.add_argument("archives",nargs="+"); p.add_argument("--size",type=int,required=True); p.add_argument("--seed",type=int,required=True)
    p=sub.add_parser("audit-estimate"); p.add_argument("manifest"); p.add_argument("plan"); p.add_argument("archives",nargs="+")
    p=sub.add_parser("plan"); p.add_argument("manifest"); p.add_argument("resources"); p.add_argument("output"); p.add_argument("archives",nargs="*"); p.add_argument("--lam",type=float,default=1)
    p=sub.add_parser("reassign"); p.add_argument("capsule"); p.add_argument("selection"); p.add_argument("output"); p.add_argument("--resource")
    a=parser.parse_args()
    if a.cmd=="prepare": result=compile_project(a.config,a.source,a.output,a.partitions); result={"run_id":result["run_id"],"tasks":len(result["tasks"])}
    elif a.cmd=="run": result=run_capsule(a.folder,a.workers,a.limit)
    elif a.cmd=="collect": result=report(a.manifest,a.archives,a.output)
    elif a.cmd=="audit-plan": result=audit_plan(a.manifest,a.archives,a.size,a.seed); write(a.output,result)
    elif a.cmd=="audit-estimate": result=audit_estimate(a.manifest,a.archives,read(a.plan))
    elif a.cmd=="plan": result=plan_tasks(a.manifest,a.archives,a.resources,a.lam); write(a.output,result)
    else: result=reassign(a.capsule,a.selection,a.output,a.resource)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
