#!/usr/bin/env python3
"""Exact read-only reflected Gray accepted-step evidence audit."""
import argparse
import json
import os
import re
import stat
import sys

MAX_BYTES=1<<20
MAX_ROWS=4096
MAX_VALUE=10**39-1
IDENTIFIER=re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,95}")
CLAIMS=("samples","transitions","encoding_errors","step_gaps","counter_errors","hamming_errors","wraps")
EXIT={"PASS":0,"FAIL":1,"REVIEW":2}
LEVEL={"PASS":0,"REVIEW":1,"FAIL":2}


class Invalid(ValueError):
    pass


def fingerprint(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def read_stable(path):
    if os.name!="posix" or not hasattr(os,"O_NOFOLLOW") or not hasattr(os,"O_NONBLOCK"):
        raise Invalid("POSIX no-follow/nonblocking read required")
    before=os.lstat(path)
    if not stat.S_ISREG(before.st_mode) or before.st_size>MAX_BYTES:
        raise Invalid("not a bounded regular file")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        opened=os.fstat(fd)
        if fingerprint(before)!=fingerprint(opened):
            raise Invalid("file changed before open")
        chunks=[]
        remaining=MAX_BYTES+1
        while remaining:
            chunk=os.read(fd,min(remaining,65536))
            if not chunk:
                break
            chunks.append(chunk)
            remaining-=len(chunk)
        raw=b"".join(chunks)
        after=os.fstat(fd)
        final=os.lstat(path)
        if (fingerprint(opened)!=fingerprint(after) or
                fingerprint(after)!=fingerprint(final) or len(raw)!=opened.st_size):
            raise Invalid("file changed during read")
        if len(raw)>MAX_BYTES:
            raise Invalid("oversized input")
        return raw
    finally:
        os.close(fd)


def unique_pairs(pairs):
    out={}
    for k,v in pairs:
        if k in out:
            raise Invalid(f"duplicate JSON key: {k!r}")
        out[k]=v
    return out


def integer(s):
    if len(s.lstrip("-"))>39:
        raise Invalid("oversized integer token")
    return int(s)


def forbidden(s):
    raise Invalid(f"unsupported JSON number: {s[:32]!r}")


def decode(raw):
    try:
        return json.loads(raw.decode("utf-8"),object_pairs_hook=unique_pairs,
                          parse_int=integer,parse_float=forbidden,parse_constant=forbidden)
    except (UnicodeError,json.JSONDecodeError,RecursionError) as exc:
        raise Invalid("invalid UTF-8/JSON") from exc


def exact(obj,required,optional=()):
    if type(obj) is not dict or not set(required)<=obj.keys()<=set(required)|set(optional):
        raise Invalid("object fields do not match schema")


def bounded_int(value,lo,hi):
    if type(value) is not int or not lo<=value<=hi:
        raise Invalid("expected bounded integer")
    return value


def audit(document):
    exact(document,("schema_version","cases"))
    if type(document["schema_version"]) is not int or document["schema_version"]!=1:
        raise Invalid("schema_version must be integer 1")
    cases=document["cases"]
    if type(cases) is not list or not 1<=len(cases)<=128:
        raise Invalid("cases must contain 1–128 entries")
    seen=set()
    total=0
    reports=[]
    for case in cases:
        exact(case,("id","width","direction","samples"),("claims",))
        name=case["id"]
        if type(name) is not str or not IDENTIFIER.fullmatch(name) or name in seen:
            raise Invalid("invalid or duplicate case id")
        seen.add(name)
        width=bounded_int(case["width"],1,128)
        direction=case["direction"]
        if type(direction) is not str or direction not in ("up","down"):
            raise Invalid("direction must be up or down")
        modulus=1<<width
        rows=case["samples"]
        if type(rows) is not list or total+len(rows)>MAX_ROWS:
            raise Invalid("sample row bound exceeded")
        total+=len(rows)
        claims=case.get("claims",{})
        exact(claims,(),CLAIMS)
        for k,v in claims.items():
            bounded_int(v,0,MAX_ROWS)
        enc=[]
        transitions=[]
        counts={k:0 for k in CLAIMS}
        counts["samples"]=len(rows)
        for row in rows:
            exact(row,("step","binary","gray"))
            step=bounded_int(row["step"],0,10**9)
            binary=bounded_int(row["binary"],-MAX_VALUE,MAX_VALUE)
            gray=bounded_int(row["gray"],-MAX_VALUE,MAX_VALUE)
            bvalid=0<=binary<modulus
            gvalid=0<=gray<modulus
            expected=binary^(binary>>1) if bvalid else None
            valid=bvalid and gvalid and gray==expected
            enc.append(dict(step=step,binary=binary,gray=gray,binary_in_range=bvalid,
                            gray_in_range=gvalid,expected_gray=expected,encoding_valid=valid))
            counts["encoding_errors"]+=not valid
        for old,new in zip(enc,enc[1:]):
            consecutive=new["step"]==old["step"]+1
            counts["transitions"]+=consecutive
            counts["step_gaps"]+=not consecutive
            expected_binary=valid_counter=distance=one_bit=wrap=None
            if consecutive and old["binary_in_range"] and new["binary_in_range"]:
                expected_binary=(old["binary"]+(1 if direction=="up" else -1))%modulus
                valid_counter=new["binary"]==expected_binary
                wrap=valid_counter and (old["binary"]==modulus-1 if direction=="up" else old["binary"]==0)
                counts["counter_errors"]+=not valid_counter
                counts["wraps"]+=wrap
            if consecutive and old["gray_in_range"] and new["gray_in_range"]:
                distance=(old["gray"]^new["gray"]).bit_count()
                one_bit=distance==1
                counts["hamming_errors"]+=not one_bit
            transitions.append(dict(from_step=old["step"],to_step=new["step"],step_consecutive=consecutive,
                                    expected_binary=expected_binary,counter_valid=valid_counter,
                                    hamming_distance=distance,one_bit=one_bit,wrap=wrap))
        missing=[k for k in CLAIMS if k not in claims]
        contradictions=[dict(field=k,claimed=claims[k],observed=counts[k])
                        for k in CLAIMS if k in claims and claims[k]!=counts[k]]
        failed=any(counts[k] for k in ("encoding_errors","step_gaps","counter_errors","hamming_errors")) or bool(contradictions)
        status="FAIL" if failed else "REVIEW" if len(rows)<2 or missing else "PASS"
        reports.append(dict(id=name,width=width,direction=direction,counts=counts,encoding_rows=enc,
                            transitions=transitions,missing_claims=missing,contradictions=contradictions,status=status))
    return dict(schema_version=1,status=max((p["status"] for p in reports),key=LEVEL.get),cases=reports)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence")
    args=parser.parse_args()
    try:
        out=audit(decode(read_stable(args.evidence)))
    except (Invalid,OSError) as exc:
        print(json.dumps({"status":"INVALID","error":str(exc)},sort_keys=True))
        return 3
    print(json.dumps(out,sort_keys=True,indent=2))
    return EXIT[out["status"]]


if __name__=="__main__":
    sys.exit(main())
