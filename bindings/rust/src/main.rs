use veindb::{Error, Store};

fn main() -> Result<(), Error> {
    let db = Store::new(&std::env::args().nth(1).expect("path"))?;
    db.create()?;
    db.batch(r#"{"vertices":[{"id":7,"kind":"Item","name":"book","props":"{}"}],"edges":[],"unlinks":[]}"#)?;
    assert!(db.get(7)?.contains("book"));
    assert_eq!(
        db.query("SELECT name FROM Item WHERE id = ?", "[7]")?,
        r#"{"columns":["name"],"rows":[["book"]]}"#
    );
    assert_eq!(db.get(9), Err(Error(-5)));
    println!("Rust ABI v1 checks passed");
    let mut writer = db.connect()?;
    writer.reserve_writes(4096)?;
    let mut snapshot = writer.snapshot()?;
    writer.begin()?;
    writer.stage(r#"{"vertices":[{"id":7,"kind":"Item","name":"journal","props":"{}"}],"edges":[],"unlinks":[]}"#)?;
    writer.commit()?;
    writer.cursor("SELECT name FROM Item", "[]")?;
    assert!(writer.next_page(1)?.contains("journal"));
    let a = writer.begin_optimistic()?;
    let b = writer.begin_optimistic()?;
    assert!(writer.optimistic_get(b, 7)?.contains("journal"));
    writer.optimistic_stage(a, r#"{"vertices":[{"id":7,"kind":"Item","name":"new","props":"{}"}],"edges":[],"unlinks":[]}"#)?;
    writer.optimistic_commit(a)?;
    assert_eq!(writer.optimistic_commit(b), Err(Error(-13)));
    writer.optimistic_rollback(b)?;
    writer.close()?;
    assert!(snapshot.get(7)?.contains("book"));
    snapshot.close()?;
    println!("Rust ABI v2 checks passed");
    Ok(())
}
