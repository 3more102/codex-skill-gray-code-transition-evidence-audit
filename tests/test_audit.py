"""Native CLI tests using independently reflected lists and bit-string distance."""
import importlib.util
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

CLI=Path(__file__).resolve().parents[1]/".agents/skills/gray-code-transition-evidence-audit/scripts/audit.py"
spec=importlib.util.spec_from_file_location("helper",CLI)
helper=importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)
CLAIMS=("samples","transitions","encoding_errors","step_gaps","counter_errors","hamming_errors","wraps")


def reflected(width):
    sequence=[0]
    for i in range(width):
        sequence=sequence+[v+(1<<i) for v in reversed(sequence)]
    return sequence


def oracle(width,direction,rows):
    seq=reflected(width)
    n=len(seq)
    enc=[]
    transitions=[]
    counts={k:0 for k in CLAIMS};counts["samples"]=len(rows)
    for row in rows:
        b,g=row["binary"],row["gray"]
        br=b in range(n);gr=g in range(n)
        expected=seq[b] if br else None
        valid=br and gr and g==expected
        enc.append(dict(**row,binary_in_range=br,gray_in_range=gr,expected_gray=expected,encoding_valid=valid))
        counts["encoding_errors"]+=not valid
    for old,new in zip(rows,rows[1:]):
        consecutive=new["step"]-old["step"]==1
        counts["transitions"]+=consecutive;counts["step_gaps"]+=not consecutive
        exp=counter=distance=one=wrap=None
        if consecutive and old["binary"] in range(n) and new["binary"] in range(n):
            if direction=="up":
                exp=old["binary"]+1 if old["binary"]<n-1 else 0
            else:
                exp=old["binary"]-1 if old["binary"]>0 else n-1
            counter=new["binary"]==exp
            wrap=counter and ((old["binary"],new["binary"]) == ((n-1,0) if direction=="up" else (0,n-1)))
            counts["counter_errors"]+=not counter;counts["wraps"]+=wrap
        if consecutive and old["gray"] in range(n) and new["gray"] in range(n):
            distance=sum(x!=y for x,y in zip(f"{old['gray']:0{width}b}",f"{new['gray']:0{width}b}"))
            one=distance==1;counts["hamming_errors"]+=not one
        transitions.append(dict(from_step=old["step"],to_step=new["step"],step_consecutive=consecutive,
                                expected_binary=exp,counter_valid=counter,hamming_distance=distance,one_bit=one,wrap=wrap))
    return counts,enc,transitions


def case(width=3,direction="up",values=(7,0,1),name="p",claim=True):
    rows=[dict(step=i+10,binary=v,gray=reflected(width)[v]) for i,v in enumerate(values)]
    p=dict(id=name,width=width,direction=direction,samples=rows)
    if claim:p["claims"]=oracle(width,direction,rows)[0]
    return p


def doc(*cases):
    return dict(schema_version=1,cases=list(cases or (case(),)))


class AuditTest(unittest.TestCase):
    def invoke(self,value=None,raw=None):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/"input"
            p.write_bytes(raw if raw is not None else json.dumps(value).encode())
            cp=subprocess.run([sys.executable,str(CLI),str(p)],capture_output=True,text=True,timeout=5)
            self.assertEqual(cp.stderr,"")
            return cp.returncode,json.loads(cp.stdout)

    def invalid(self,value=None,raw=None):
        rc,out=self.invoke(value,raw)
        self.assertEqual((rc,out["status"]),(3,"INVALID"))

    def test_up_wrap(self):
        rc,out=self.invoke(doc())
        self.assertEqual((rc,out["cases"][0]["counts"]["wraps"]),(0,1))

    def test_down_wrap(self):
        rc,out=self.invoke(doc(case(direction="down",values=(0,7,6))))
        self.assertEqual((rc,out["cases"][0]["counts"]["wraps"]),(0,1))

    def test_width_one_cycle(self):
        self.assertEqual(self.invoke(doc(case(width=1,values=(0,1,0,1))))[0],0)

    def test_full_gray_cycle(self):
        self.assertEqual(self.invoke(doc(case(width=7,values=tuple(range(128))+(0,))))[0],0)

    def test_large_width_wrap(self):
        m=2**128-1
        p=dict(id="p",width=128,direction="up",samples=[
            dict(step=0,binary=m,gray=2**127),dict(step=1,binary=0,gray=0)],
            claims=dict(samples=2,transitions=1,encoding_errors=0,step_gaps=0,counter_errors=0,hamming_errors=0,wraps=1))
        self.assertEqual(self.invoke(doc(p))[0],0)

    def test_bad_gray_encoding(self):
        p=case();p["samples"][0]["gray"]=0
        p["claims"]=oracle(3,"up",p["samples"])[0]
        rc,out=self.invoke(doc(p))
        self.assertEqual((rc,out["cases"][0]["counts"]["encoding_errors"]),(1,1))

    def test_out_of_range_binary(self):
        p=case();p["samples"][0]["binary"]=-1;p["claims"]=oracle(3,"up",p["samples"])[0]
        rc,out=self.invoke(doc(p)); c=out["cases"][0]
        self.assertEqual(rc,1)
        self.assertIsNone(c["encoding_rows"][0]["expected_gray"])
        self.assertIsNone(c["transitions"][0]["counter_valid"])
        self.assertTrue(c["transitions"][0]["one_bit"])

    def test_out_of_range_gray(self):
        p=case();p["samples"][0]["gray"]=8;p["claims"]=oracle(3,"up",p["samples"])[0]
        rc,out=self.invoke(doc(p));t=out["cases"][0]["transitions"][0]
        self.assertEqual(rc,1);self.assertTrue(t["counter_valid"]);self.assertIsNone(t["one_bit"])

    def test_gap_no_inference(self):
        p=case();p["samples"][1]["step"]=15;p["claims"]=oracle(3,"up",p["samples"])[0]
        rc,out=self.invoke(doc(p));t=out["cases"][0]["transitions"][0]
        self.assertEqual(rc,1)
        self.assertFalse(t["step_consecutive"])
        for k in ("counter_valid","expected_binary","one_bit","hamming_distance","wrap"):self.assertIsNone(t[k])

    def test_duplicate_step_evidence_fail(self):
        p=case();p["samples"][1]["step"]=p["samples"][0]["step"]
        self.assertEqual(self.invoke(doc(p))[0],1)

    def test_wrong_direction(self):
        p=case(direction="down",values=(1,2))
        rc,out=self.invoke(doc(p))
        self.assertEqual((rc,out["cases"][0]["counts"]["counter_errors"]),(1,1))

    def test_hamming_failure(self):
        p=case(values=(0,2))
        rc,out=self.invoke(doc(p))
        self.assertEqual((rc,out["cases"][0]["counts"]["hamming_errors"]),(1,1))

    def test_empty_trace_review(self):
        self.assertEqual(self.invoke(doc(case(values=())))[0],2)

    def test_single_trace_review(self):
        self.assertEqual(self.invoke(doc(case(values=(1,))))[0],2)

    def test_missing_claim_review(self):
        rc,out=self.invoke(doc(case(claim=False)))
        self.assertEqual((rc,out["cases"][0]["missing_claims"]),(2,list(CLAIMS)))

    def test_contradiction(self):
        p=case();p["claims"]["wraps"]=0
        rc,out=self.invoke(doc(p))
        self.assertEqual((rc,out["cases"][0]["contradictions"]),(1,[dict(field="wraps",claimed=0,observed=1)]))

    def test_accurate_bad_claim_still_fail(self):
        p=case(values=(0,2))
        rc,out=self.invoke(doc(p))
        self.assertEqual((rc,out["cases"][0]["contradictions"]),(1,[]))

    def test_aggregate_review(self):
        self.assertEqual(self.invoke(doc(case(name="a"),case(name="b",values=(0,))))[0],2)

    def test_aggregate_fail(self):
        self.assertEqual(self.invoke(doc(case(name="a",claim=False),case(name="b",values=(0,3))))[0],1)

    def test_seeded_independent_oracle(self):
        rng=random.Random(3907); cases=[]; expected=[]
        for i in range(96):
            w=rng.randrange(1,9); n=1<<w; direction=rng.choice(("up","down"))
            vals=[(rng.randrange(n))] if i%12 else []
            for j in range(rng.randrange(2,18)):
                if not vals:break
                vals.append((vals[-1]+(1 if direction=="up" else -1))%n)
            p=case(w,direction,vals,f"p{i}",False)
            if vals and i%5==0:p["samples"][0]["gray"]=n
            if len(vals)>1 and i%7==0:p["samples"][1]["binary"]=-1
            if len(vals)>2 and i%11==0:p["samples"][2]["step"]+=2
            if len(vals)>3 and i%13==0:p["samples"][3]["gray"]^=1
            counts,enc,trans=oracle(w,direction,p["samples"])
            p["claims"]=dict(counts)
            if i%17==0:del p["claims"]["wraps"]
            if i%19==0:p["claims"]["samples"]+=1
            status="FAIL" if any(counts[k] for k in ("encoding_errors","step_gaps","counter_errors","hamming_errors")) or i%19==0 else "REVIEW" if len(vals)<2 or i%17==0 else "PASS"
            expected.append((counts,enc,trans,status));cases.append(p)
        # Split to safely honor bounded max read size regardless of formatting.
        for start in (0,48):
            rc,out=self.invoke(doc(*cases[start:start+48]))
            self.assertEqual(rc,1)
            self.assertEqual([(p["counts"],p["encoding_rows"],p["transitions"],p["status"]) for p in out["cases"]],expected[start:start+48])

    def test_width_invalid(self):
        for v in (0,129,True,"3"):
            p=case();p["width"]=v;self.invalid(doc(p))

    def test_direction_invalid(self):
        p=case();p["direction"]="forward";self.invalid(doc(p))

    def test_duplicate_id(self):
        self.invalid(doc(case(),case()))

    def test_bad_id(self):
        p=case();p["id"]="3bad";self.invalid(doc(p))

    def test_step_type(self):
        p=case();p["samples"][0]["step"]=True;self.invalid(doc(p))

    def test_step_bound(self):
        p=case();p["samples"][0]["step"]=-1;self.invalid(doc(p))

    def test_binary_type(self):
        for v in (True,"1",1.0,None):
            p=case();p["samples"][0]["binary"]=v;self.invalid(doc(p))

    def test_integer_bound(self):
        p=case();p["samples"][0]["gray"]=10**39;self.invalid(doc(p))

    def test_claim_bool_invalid(self):
        p=case();p["claims"]["wraps"]=True;self.invalid(doc(p))

    def test_claim_count_bound(self):
        p=case();p["claims"]["wraps"]=4097;self.invalid(doc(p))

    def test_unknown_claim(self):
        p=case();p["claims"]["extra"]=0;self.invalid(doc(p))

    def test_claim_null(self):
        p=case();p["claims"]=None;self.invalid(doc(p))

    def test_extra_row_field(self):
        p=case();p["samples"][0]["extra"]=0;self.invalid(doc(p))

    def test_missing_row_field(self):
        p=case();del p["samples"][0]["gray"];self.invalid(doc(p))

    def test_empty_cases_invalid(self):
        self.invalid(dict(schema_version=1,cases=[]))

    def test_row_bound(self):
        p=case();p["samples"]=[dict(step=i,binary=0,gray=0) for i in range(4097)];self.invalid(doc(p))

    def test_case_bound(self):
        self.invalid(doc(*(case(name=f"p{i}") for i in range(129))))

    def test_wrong_version(self):
        d=doc();d["schema_version"]=True;self.invalid(d)

    def test_duplicate_json_key(self):
        self.invalid(raw=b'{"schema_version":1,"schema_version":1}')

    def test_nan_float(self):
        self.invalid(raw=b'{"schema_version":NaN}')
        self.invalid(raw=b'{"schema_version":1.0}')

    def test_bad_utf8(self):
        self.invalid(raw=b'\xff')

    def test_deep_json(self):
        self.invalid(raw=b'['*2000+b']'*2000)

    def test_oversize(self):
        self.invalid(raw=b' '*((1<<20)+1))

    def test_nonregular_file(self):
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory);f=d/"file";f.write_text("{}")
            l=d/"link";l.symlink_to(f);q=d/"fifo";os.mkfifo(q)
            for path in (l,q,d):
                cp=subprocess.run([sys.executable,str(CLI),str(path)],capture_output=True,timeout=3)
                self.assertEqual(cp.returncode,3)

    def test_change_preopen(self):
        with tempfile.TemporaryDirectory() as directory:
            f=Path(directory)/"file";f.write_text("{}");orig=os.open
            def change(path,*args):
                f.write_text('{"new":1}')
                return orig(path,*args)
            with patch.object(helper.os,"open",change):
                with self.assertRaisesRegex(helper.Invalid,"before open"):helper.read_stable(f)

    def test_change_midread(self):
        with tempfile.TemporaryDirectory() as directory:
            f=Path(directory)/"file";f.write_text("{}");orig=os.read;modified=False
            def change(fd,n):
                nonlocal modified
                if not modified:
                    modified=True;f.write_text('{"new":1}')
                return orig(fd,n)
            with patch.object(helper.os,"read",change):
                with self.assertRaisesRegex(helper.Invalid,"during read"):helper.read_stable(f)

    def test_replaced_final_path(self):
        with tempfile.TemporaryDirectory() as directory:
            f=Path(directory)/"file";f.write_text("{}");g=Path(directory)/"new";g.write_text("{}");orig=os.read
            def change(fd,n):
                chunk=orig(fd,n)
                if not chunk:os.replace(g,f)
                return chunk
            with patch.object(helper.os,"read",change):
                with self.assertRaisesRegex(helper.Invalid,"during read"):helper.read_stable(f)


if __name__=="__main__":unittest.main()
