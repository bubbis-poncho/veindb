"""Cross-check all principal projected four-cycle queries in an independent SQL engine."""
from pathlib import Path
import sqlite3, json
from cycle import history, attribute, digest

def main():
    commits=history()
    records=[]
    for case in json.loads(Path(__file__).with_name('cycle.json').read_text())['cases']:
        events=list(commits.items())[:24 if case['window']!='all' else len(commits)]
        with sqlite3.connect(':memory:') as db:
            db.executescript('CREATE TABLE files(a,b); CREATE TABLE tests(b,c); CREATE TABLE props(file,d);')
            paths=set()
            for b,files in events:
                for p in sorted(files):
                    paths.add(p)
                    if p.endswith('_tests.blood'): db.execute('INSERT INTO tests VALUES (?,?)',(b,p))
                    else: db.execute('INSERT INTO files VALUES (?,?)',(p,b))
            for p in sorted(paths):
                db.executemany('INSERT INTO props VALUES (?,?)',[(p,d) for d in sorted(attribute(p,case['attribute']))])
            db.execute('CREATE VIEW cycle AS SELECT a,f.b,c,l.d FROM files f JOIN tests t ON f.b=t.b JOIN props l ON l.file=f.a JOIN props r ON r.file=t.c AND r.d=l.d')
            pairs=db.execute('SELECT DISTINCT a,c FROM cycle').fetchall()
            opposite=db.execute('SELECT COUNT(*) FROM (SELECT DISTINCT b,d FROM cycle)').fetchone()[0]
            count=db.execute('SELECT COUNT(*) FROM cycle').fetchone()[0]
            if (digest(pairs),len(pairs),opposite,count)!=(case['output_sha256'],case['distinct_ac'],case['distinct_bd'],case['witnesses']):
                raise ValueError(case)
            records.append([case['window'],case['attribute'],len(pairs),opposite,count,digest(pairs)])
        db.close()
    print(json.dumps(records,indent=2))
if __name__=="__main__": main()
