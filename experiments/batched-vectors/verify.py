"""Audit all frozen runs, repeat the arithmetic checks and verify internal links."""
from pathlib import Path
import hashlib, json, os, re, subprocess, sys
if not __debug__: raise RuntimeError('Run without -O')
root=Path(__file__).resolve().parent
def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
manifest=(root/'SHA256SUMS').read_text().splitlines()
for line in manifest:
    digest,name=line.split('  ',1)
    f=root/name
    assert f.resolve().is_relative_to(root) and sha(f)==digest,name
for f in root.rglob('*.md'):
    for path in re.findall(r'\]\(([^)]+)\)',f.read_text()):
        if path.startswith('https://'):continue
        rel=(f.parent/path.split('#')[0]).resolve()
        assert rel.is_relative_to(root) and rel.is_file(),(f,path)
procs=observations=inputs=0
stable={}
common=None
for d in (root,root/'fused',root/'paired',root/'sizing'):
    assert subprocess.check_output([sys.executable,'-B',d/'replay.py'])==(d/'results.txt').read_bytes(),d
    h,*records=map(json.loads,(d/'native.jsonl').read_text().splitlines())
    identity=[h[k] for k in ('engine','compiler','lock','tfidf','cpu','platform')]
    if common is None:common=identity
    assert common==identity
    procs+=len(records)
    for rec in records:
        inputs+=rec['rows'][0]['width']
        for r in rec['rows']:
            observations+=r['width']*(1+len(r['ns']))
            key=r['shape'],r['width'],h['modes'][r['mode']]
            fields=('dims','n','reads','scored','peak','pending','first_ids','first_scores','qualified','packed_bytes','flat_bytes')
            value=[r[k] for k in fields]
            assert stable.setdefault(key,value)==value,key
assert (procs,inputs,observations)==(114,1060,101448)
assert subprocess.check_output([sys.executable,'-B',root/'paired/compare.py'])==(root/'paired/comparisons.md').read_bytes()
print(len(manifest),'checksums verified. All four report replays, source identities, comparisons, shared counters and relative links verified.')
print(procs,'fresh processes,',inputs,'input query instances across fixtures and runs,',observations,'answer checks including repetitions.')
