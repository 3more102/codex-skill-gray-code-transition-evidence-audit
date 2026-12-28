"""Independent bit-string Gray-code and transition witness oracle."""
import json, random, subprocess, sys, tempfile
from pathlib import Path
from collections import Counter
script=Path(sys.argv[1]).resolve();rng=random.Random(394401)
keys=('samples','transitions','encoding_errors','step_gaps','counter_errors','hamming_errors','wraps')
def gray(b,w):
    bits=f"{b:0{w}b}"
    return int(bits[0]+''.join('1' if bits[j]!=bits[j-1] else '0' for j in range(1,w)),2)
summary=Counter();totalrows=totalpairs=0
for i in range(240):
    kind=i%6; w=[1,2,3,7,8,16,31,64,127,128][(i//6)%10]
    modulus=2**w;direction='up' if (i//6)%2 else 'down'
    delta=1 if direction=='up' else -1
    start=modulus-1 if direction=='up' else 0
    if i%7==0:start=rng.randrange(modulus)
    samples=[]
    first=rng.randrange(100)
    for j in range(5 if kind!=1 or (i//6)%2==0 else 1):
        b=(start+j*delta)%modulus
        samples.append({'step':first+j,'binary':b,'gray':gray(b,w)})
    if kind==2:
        if (i//6)%3==0:samples[2]['gray']=modulus
        elif (i//6)%3==1:samples[2]['binary']=-1
        else:samples[2]['gray']=samples[2]['gray']^1
    if kind==3:
        for j in range(2,len(samples)):samples[j]['step']+=1
    if kind==4:
        samples[2]['binary']=samples[1]['binary'];samples[2]['gray']=samples[1]['gray']
    counts=dict.fromkeys(keys,0);counts['samples']=len(samples)
    enc=[]
    for s in samples:
        bv=0<=s['binary']<modulus;gv=0<=s['gray']<modulus
        expected=gray(s['binary'],w) if bv else None
        e={**s,'binary_in_range':bv,'gray_in_range':gv,'expected_gray':expected,'encoding_valid':bv and gv and expected==s['gray']}
        counts['encoding_errors']+=int(not e['encoding_valid'])
        enc.append(e)
    trs=[]
    for a,b in zip(enc,enc[1:]):
        consecutive=b['step']-a['step']==1
        c={'from_step':a['step'],'to_step':b['step'],'step_consecutive':consecutive,'expected_binary':None,'counter_valid':None,'hamming_distance':None,'one_bit':None,'wrap':None}
        counts['step_gaps']+=int(not consecutive);counts['transitions']+=int(consecutive)
        if consecutive and a['binary_in_range'] and b['binary_in_range']:
            v=a['binary']+delta
            wrap=v<0 or v>=modulus
            if v<0:v+=modulus
            if v>=modulus:v-=modulus
            c['expected_binary']=v;c['counter_valid']=v==b['binary'];c['wrap']=wrap and c['counter_valid']
            counts['counter_errors']+=int(not c['counter_valid']);counts['wraps']+=int(c['wrap'])
        if consecutive and a['gray_in_range'] and b['gray_in_range']:
            g1=f"{a['gray']:0{w}b}";g2=f"{b['gray']:0{w}b}"
            h=sum(x!=y for x,y in zip(g1,g2))
            c['hamming_distance']=h;c['one_bit']=h==1;counts['hamming_errors']+=int(h!=1)
        trs.append(c)
    claims=dict(counts)
    if kind==1:claims.pop('wraps')
    if kind==5:claims['encoding_errors']+=1
    missing=[k for k in keys if k not in claims]
    contra=[{'field':k,'claimed':claims[k],'observed':counts[k]} for k in keys if k in claims and claims[k]!=counts[k]]
    status='FAIL' if contra or any(counts[k] for k in keys[2:-1]) else 'REVIEW' if missing or len(samples)<2 else 'PASS'
    case={'id':f'Case{i}','width':w,'direction':direction,'samples':samples,'claims':claims}
    expected={'schema_version':1,'status':status,'cases':[{'id':case['id'],'width':w,'direction':direction,'counts':counts,'encoding_rows':enc,'transitions':trs,'missing_claims':missing,'contradictions':contra,'status':status}]}
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'input.json';f.write_text(json.dumps({'schema_version':1,'cases':[case]}))
        a,b=[subprocess.run([sys.executable,str(script),str(f)],capture_output=True,check=False) for _ in range(2)]
        assert (a.returncode,a.stdout,a.stderr)==(b.returncode,b.stdout,b.stderr),(i,a.stderr)
        assert a.returncode=={'PASS':0,'FAIL':1,'REVIEW':2}[status],(i,a.stdout,a.stderr,expected)
        assert json.loads(a.stdout)==expected,(i,json.loads(a.stdout),expected)
    totalrows+=len(samples);totalpairs+=len(trs);summary[status]+=1
print(json.dumps({'cases':240,'rows':totalrows,'adjacent_pairs':totalpairs,'repeat_identical':240,'counts':dict(summary),'oracle':'binary string adjacent-bit reflection and Hamming string comparison'},sort_keys=True,indent=2))
