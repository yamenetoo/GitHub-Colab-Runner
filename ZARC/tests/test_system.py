import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import zarc

ROOT=Path(__file__).resolve().parents[1]

class SystemTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.out=self.root/"export"
        self.m=zarc.compile_project(ROOT/"examples/config.json",ROOT/"examples/experiment.py",self.out,3)
        self.manifest=self.out/"manifest.json"
        self.dirs=[]
        for i in range(1,4):
            d=self.root/f"worker{i}"
            with zipfile.ZipFile(self.out/f"capsule_{i:03d}.zip") as z:
                z.extractall(d)
            self.dirs.append(d)

    def test_partition(self):
        ids=[i for d in self.dirs for i in zarc.read(d/"assignment.json")]
        self.assertEqual(len(ids),30)
        self.assertEqual(len(set(ids)),30)
        self.assertEqual(set(ids),set(zarc.manifest_check(self.m)))
        self.assertEqual(len({t["seed"] for t in self.m["tasks"]}),30)

    def test_resume_and_merge(self):
        a=zarc.run_capsule(self.dirs[0],limit=3)
        self.assertEqual(a["executed"],3)
        b=zarc.run_capsule(self.dirs[0],workers=2)
        self.assertEqual(b["executed"],7)
        self.assertEqual(b["completed"],10)
        self.assertEqual(zarc.run_capsule(self.dirs[0])["executed"],0)
        for d in self.dirs[1:]:
            zarc.run_capsule(d)
        archives=[d/"results.zip" for d in self.dirs]
        report=zarc.report(self.manifest,archives+[archives[0]],self.root/"report")
        self.assertEqual(report["completed"],30)
        self.assertEqual(report["coverage_min"],1)
        self.assertLess(abs(report["complete_mean"]-3.14159),0.03)

    def test_missing_and_audit(self):
        zarc.run_capsule(self.dirs[0])
        arc=self.dirs[0]/"results.zip"
        r=zarc.report(self.manifest,[arc],self.root/"report")
        self.assertEqual(len(r["missing"]),20)
        self.assertIsNone(r["complete_mean"])
        plan=zarc.audit_plan(self.manifest,[arc],20,55)
        zarc.write(self.root/"audit.json",plan)
        zarc.reassign(self.out/"capsule_001.zip",self.root/"audit.json",self.root/"audit.zip")
        d=self.root/"audit"
        with zipfile.ZipFile(self.root/"audit.zip") as z:
            z.extractall(d)
        zarc.run_capsule(d)
        archives=[arc,d/"results.zip"]
        estimate=zarc.audit_estimate(self.manifest,archives,plan)
        full=zarc.report(self.manifest,archives,self.root/"all")
        self.assertAlmostEqual(estimate["estimate"],full["complete_mean"])
        self.assertEqual(estimate["design_variance"],0)
        with self.assertRaises(ValueError):
            zarc.audit_estimate(self.manifest,[arc],plan)

    def test_tampering_and_conflict(self):
        d=self.dirs[0]; zarc.run_capsule(d,limit=1)
        arc=d/"results.zip"
        with zipfile.ZipFile(arc) as z:
            rows=json.loads(z.read("results.json"))
        row=rows[0]; row["value"]+=1
        bad=self.root/"bad.zip"
        with zipfile.ZipFile(bad,"w") as z:
            z.writestr("results.json",zarc.canonical(rows))
        with self.assertRaises(ValueError):
            zarc.collect(self.manifest,[bad])
        row["sha256"]=zarc.digest(zarc.canonical({k:v for k,v in row.items() if k!="sha256"}))
        with zipfile.ZipFile(bad,"w") as z:
            z.writestr("results.json",zarc.canonical(rows))
        with self.assertRaises(ValueError):
            zarc.collect(self.manifest,[arc,bad])

    def test_code_change_rejected(self):
        d=self.dirs[0]
        with (d/"experiment.py").open("a",encoding="utf-8") as f:
            f.write("\n# modified\n")
        with self.assertRaises(ValueError):
            zarc.run_capsule(d)

    def test_notebook(self):
        nb=zarc.read(self.out/"capsule_001.ipynb")
        script=self.root/"notebook.py"
        script.write_text("".join(nb["cells"][1]["source"]),encoding="utf-8")
        subprocess.run([sys.executable,str(script)],cwd=self.root,check=True)
        self.assertTrue((self.root/"capsule_001/results.zip").is_file())

    def test_scheduler(self):
        self.assertGreater(zarc.priority(1,0,0.9,1),zarc.priority(1,1,0.9,1))
        p=zarc.plan_tasks(self.manifest,[],ROOT/"examples/resources.json")
        self.assertEqual(set(p["assignments"]),{"local"})
        self.assertEqual(len(p["assignments"]["local"]),10)
        self.assertEqual(len(p["unassigned"]),20)
        self.assertEqual(len(set(p["assignments"]["local"])),10)

    def test_reproducibility(self):
        d=self.dirs[0]
        a=zarc.execute_one((d,self.m,self.m["tasks"][0]))
        b=zarc.execute_one((d,self.m,self.m["tasks"][0]))
        self.assertEqual(a,b)

if __name__=="__main__":
    unittest.main()
