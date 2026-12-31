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
    if let Some(root) = std::env::var_os("VEIN_FIXTURES") {
        let path = format!("{}-flow", std::env::args().nth(1).unwrap());
        workflows(&path, std::path::Path::new(&root))?;
    }
    println!("Rust ABI v2 checks passed");
    Ok(())
}

fn workflows(path: &str, root: &std::path::Path) -> Result<(), Error> {
    let input = |name| std::fs::read_to_string(root.join(format!("{name}.json"))).unwrap();
    let db = Store::new(path)?;
    db.create()?;
    db.batch(&input("seed"))?;
    let mut s = db.connect()?;
    assert!(s.head()?.contains(r#""revision":2"#));
    s.name_snapshot("base")?;
    s.branch("draft", "base")?;
    s.edit_branch("draft", &input("edit"), false)?;
    assert!(s.diff("draft")?.contains("corrected"));
    assert!(s.compare("draft")?.contains(r#""conflicts":[]"#));
    let lexical = input("lexical");
    assert_eq!(s.lexical_search(&lexical)?, "[]");
    let result = s.hybrid(&input("hybrid"), &input("values"))?;
    let (_, tail) = result.split_once(r#""rows":[[102,"corrected","#).unwrap();
    let (first, second) = tail.split_once(r#"],[101,"original","#).unwrap();
    assert!((first.parse::<f64>().unwrap() - 1.0).abs() < 1e-9);
    let score: f64 = second.strip_suffix("]]}").unwrap().parse().unwrap();
    assert!((score - 0.8).abs() < 1e-9);
    assert_eq!(s.watch(&input("small_watch"), "[]"), Err(Error(-12)));
    let seed = s.watch(&input("ranked"), "[]")?;
    assert!(seed.contains(r#""initial":[{"id":101,"#));
    let token = watch_token(&seed);
    assert_eq!(s.watch(&input("small_join"), "[1]"), Err(Error(-12)));
    let joined = s.watch(&input("join"), "[1]")?;
    assert!(joined.contains(r#""initial":[{"key":"west","total":{"count":1,"sum":1}}]"#));
    let join_token = watch_token(&joined);
    let counts = s.watch(&input("count_join"), "[1]")?;
    let trails = s.watch(&input("trails"), "[92]")?;
    assert!(counts.contains(r#""initial":1}"#));
    assert!(trails.contains(r#""initial":0}"#));
    assert_eq!(s.merge("draft")?, "3");
    let sql = |name| std::fs::read_to_string(root.join(format!("{name}.sql"))).unwrap();
    assert_eq!(s.query(&sql("shared"), "[92,91]")?, input("shared_rows"));
    assert_eq!(s.query(&sql("grouped"), "[1]")?, input("grouped_rows"));
    assert_eq!(s.poll(watch_token(&counts), 1)?, input("count_page"));
    assert_eq!(s.poll(watch_token(&trails), 1)?, input("trail_page"));
    s.unwatch(watch_token(&counts))?;
    s.unwatch(watch_token(&trails))?;
    assert_eq!(s.poll(join_token, 1)?, input("join_page"));
    s.unwatch(join_token)?;
    assert_eq!(s.lexical_search(&input("limited_text")), Err(Error(-12)));
    let hits = s.lexical_search(&lexical)?;
    assert!(hits.starts_with(r#"[{"id":102,"#) && hits.contains(r#""text":"blue""#));
    assert_eq!(s.poll(token, 0), Err(Error(-1)));
    assert!(s.poll(token, 1)?.contains(r#""id":102,"#));
    s.unwatch(token)?;
    assert_eq!(s.poll(token, 1), Err(Error(-1)));
    assert!(s.storage_stats()?.contains("descriptor_budget"));
    assert!(s.as_of(101, 2)?.contains("original"));
    assert_eq!(s.remember(&input("memory"))?, "4");
    assert!(s.recall(&input("recall"))?.contains("atlas"));
    s.close()?;
    let mut reopened = db.connect()?;
    assert!(reopened.changes(2, 1)?.contains("corrected"));
    reopened.branch("reject", "base")?;
    reopened.edit_branch("reject", &input("reject"), false)?;
    assert_eq!(reopened.merge("reject"), Err(Error(-13)));
    assert!(reopened.diff("reject")?.contains("rival"));
    reopened.discard("reject")?;
    reopened.discard("base")?;
    reopened.retain_from(3)?;
    assert_eq!(reopened.changes(2, 1), Err(Error(-13)));
    assert!(reopened.changes(3, 1)?.contains("atlas"));
    let fresh = reopened.watch(&input("ranked"), "[]")?;
    assert!(fresh.contains(r#""revision":4,"initial":[{"id":102,"#));
    reopened.unwatch(watch_token(&fresh))?;
    assert_eq!(reopened.vector_search(&input("limited")), Err(Error(-12)));
    let query = input("vector");
    assert!(reopened
        .vector_search(&query)?
        .contains(r#""cached":false,"hits":[{"id":101,"#));
    assert!(reopened.vector_search(&query)?.contains(r#""cached":true"#));
    assert_eq!(reopened.append_groups(&input("groups"))?, "6");
    assert!(reopened
        .vector_search(&query)?
        .contains(r#""cached":false,"hits":[{"id":2001,"#));
    assert!(reopened.maintain()?.contains(r#""auto_compact_faults":0"#));
    reopened.close()
}

fn watch_token(seed: &str) -> u64 {
    seed.strip_prefix(r#"{"token":"#)
        .unwrap()
        .split_once(',')
        .unwrap()
        .0
        .parse()
        .unwrap()
}
