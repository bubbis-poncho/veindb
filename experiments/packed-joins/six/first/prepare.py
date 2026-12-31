"""Run after native/prepare.py on a separate disposable copy."""
from pathlib import Path
src=Path(__file__).resolve().parent
p=Path("graph/lab.blood")
s=p.read_text()
s=s.replace("priv struct LabIndex {","""priv struct LabIndex {
    ae: CycleArm = CycleArm {},
    third: Map<u64,Vec<LabWord>> = Map.new(),""")
s=s.replace("            else if !packed {","""            else if side == 4 { cycle_append(mut idx.ae.forward,src,dst,mut w)? }
            else if side == 5 {
                if idx.ranks.get_view(src) is .Some(pos) { lab_post(mut idx.third,dst,pos,mut w)? }
            }
            else if side == 6 { cycle_append(mut idx.cb.reverse,dst,src,mut w)? }
            else if !packed {""")
p.write_text(s+'\n'+(src/'extra.blood').read_text())
p=Path("pilot/lab.blood")
s=p.read_text().replace('["R","S","T","U"]','["A","a","B","b","C","c"]')
s=s[:s.index('    let plans:')]+'''    let rotation = std.bytes.load_u64_be(buf,offset)
    for turn in 0..17 {
        for step in 0..16 {
            let shift = if step%2 == 1 { (step+1)/2 } else { 16-step/2 }
            let slot = (shift+turn+rotation)%16
            let at = offset+8
            let valid = true
            let start = std.perf.now_ns()
            db.tri_lab(slot,{ a,c =>
                if at+16 > buf.len() || a != std.bytes.load_u64_be(buf,at) ||
                    c != std.bytes.load_u64_be(buf,at+8) { valid = false }
                at += 16
            })?
            let elapsed = std.perf.now_ns()-start
            if !valid || at != buf.len() { fail Failure.WrongResult }
            std.sys.Stdio.write_out("$turn $slot $elapsed\\n")?
        }
    }
}
'''
s=s[:s.index('@derive')]+s[s.index('priv fn cycle_trial'):]
p.write_text(s)
