"""Run in the specified VeinDB archive. Main entry point is kept for lint reachability."""
from pathlib import Path
import shutil
here = Path(__file__).resolve().parent
shutil.copyfile(here/'lab.blood', 'graph/lab.blood')
p=Path('pilot/main.blood')
s=p.read_text()
assert 'lab_each' not in s and 'let args = std.os.args()' in s
s=s.replace('pub fn main() fails { Failure,', 'pub fn main() fails { vein.QueryCancelled, Failure,',1)
p.write_text(s.replace('let args = std.os.args()', '''let args = std.os.args()
        if args.len() == 2 && args[0] == "lab" {
            let db = vein.Database.create(args[1])?
            {
                errdefer db.close_quiet()
                cycle_trial(mut db,"case")?
            }
            db.close()?
            return
        }''',1))
s=Path('scripts/instance-cycle.blood').read_text()
s=s.replace('    slot: u64,', '    turn: u64,\n    slot: u64,').replace('mode: str, folder: str','mode: str')
s=s[:s.index('    let plans:')] + '''    let plans: Vec<vein.CyclePlan> = [.Auto,.Expand,.Intersect,.Group,.ProbeB,.ProbeD]
    let rotation = std.bytes.load_u64_be(buf,offset)
    for turn in 0..15 {
      for step in 0..14 {
        let shift = if step%2 == 1 { (step+1)/2 } else { 14-step/2 }
        let slot = (shift+turn+rotation)%14
        let query = vein.CycleQuery { ab:"R",cb:"S",cd:"T",ad:"U",plan:if slot < 6 { plans[slot] } else { .Auto } }
        let budget = vein.CycleBudget { max_examined: 100000000, max_bytes: 134217728 }
''' + s[s.index('        let at = offset+8'):]
s=s.replace('if slot == 6 {','if slot >= 6 {').replace('db.cycle_spill_each("$folder-spill",query,budget','db.lab_each(query,slot,budget')
s=s.replace('CycleTime { slot,', 'CycleTime { turn, slot,')
Path('pilot/lab.blood').write_text(s+'}\n')
