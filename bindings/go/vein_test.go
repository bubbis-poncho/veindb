package vein

import (
	"encoding/json"
	"math"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestBindings(t *testing.T) {
	s, err := New(filepath.Join(t.TempDir(), "sample"))
	if err != nil {
		t.Fatal(err)
	}
	if err := s.Create(); err != nil {
		t.Fatal(err)
	}
	if err := s.Batch([]byte(`{"vertices":[{"id":7,"kind":"Item","name":"book","props":"{}"}],"edges":[],"unlinks":[]}`)); err != nil {
		t.Fatal(err)
	}
	item, err := s.Get(7)
	if err != nil || !strings.Contains(string(item), "book") {
		t.Fatalf("get %s %v", item, err)
	}
	result, err := s.Query("SELECT name FROM Item WHERE id = ?", []byte("[7]"))
	if err != nil || string(result) != `{"columns":["name"],"rows":[["book"]]}` {
		t.Fatalf("query %s %v", result, err)
	}
	if _, err := s.Get(8); err != Error(-5) {
		t.Fatalf("missing status %v", err)
	}
	w, err := s.Connect()
	if err != nil {
		t.Fatal(err)
	}
	defer w.Close()
	if err = w.ReserveWrites(4096); err != nil {
		t.Fatal(err)
	}
	r, err := w.Snapshot()
	if err != nil {
		t.Fatal(err)
	}
	defer r.Close()
	if err = w.Begin(); err != nil {
		t.Fatal(err)
	}
	if err = w.Stage([]byte(`{"vertices":[{"id":7,"kind":"Item","name":"journal","props":"{}"}],"edges":[],"unlinks":[]}`)); err != nil {
		t.Fatal(err)
	}
	if err = w.Commit(); err != nil {
		t.Fatal(err)
	}
	if err = w.Cursor("SELECT name FROM Item", []byte("[]")); err != nil {
		t.Fatal(err)
	}
	if page, err := w.Next(1); err != nil || !strings.Contains(string(page), "journal") {
		t.Fatal(string(page), err)
	}
	a, err := w.BeginOptimistic()
	if err != nil {
		t.Fatal(err)
	}
	b, err := w.BeginOptimistic()
	if err != nil {
		t.Fatal(err)
	}
	if _, err = w.OptimisticGet(b, 7); err != nil {
		t.Fatal(err)
	}
	if err = w.OptimisticStage(a, []byte(`{"vertices":[{"id":7,"kind":"Item","name":"new","props":"{}"}],"edges":[],"unlinks":[]}`)); err != nil {
		t.Fatal(err)
	}
	if err = w.OptimisticCommit(a); err != nil {
		t.Fatal(err)
	}
	if err = w.OptimisticCommit(b); err != Error(-13) {
		t.Fatalf("expected conflict, got %v", err)
	}
	if err = w.OptimisticRollback(b); err != nil {
		t.Fatal(err)
	}
	if err = w.Close(); err != nil {
		t.Fatal(err)
	}
	if old, err := r.Get(7); err != nil || !strings.Contains(string(old), "book") {
		t.Fatal(string(old), err)
	}
}

func TestWorkflows(t *testing.T) {
	root := os.Getenv("VEIN_FIXTURES")
	if root == "" {
		t.Skip("run scripts/abi-check to prepare the shared workflow inputs")
	}
	must := func(err error) {
		t.Helper()
		if err != nil {
			t.Fatal(err)
		}
	}
	read := func(b []byte, err error) []byte {
		t.Helper()
		must(err)
		if !json.Valid(b) {
			t.Fatalf("invalid JSON %s", b)
		}
		return b
	}
	input := func(name string) []byte {
		return read(os.ReadFile(filepath.Join(root, name+".json")))
	}
	check := func(b []byte, expected string) {
		t.Helper()
		if !strings.Contains(string(b), expected) {
			t.Fatalf("missing %s in %s", expected, b)
		}
	}
	store, err := New(filepath.Join(t.TempDir(), "workflow"))
	must(err)
	must(store.Create())
	must(store.Batch(input("seed")))
	s, err := store.Connect()
	must(err)
	defer s.Close()
	check(read(s.Head()), `"revision":2`)
	read(s.NameSnapshot("base"))
	read(s.Branch("draft", "base"))
	read(s.EditBranch("draft", input("edit"), false))
	check(read(s.Diff("draft")), "corrected")
	check(read(s.Compare("draft")), `"conflicts":[]`)
	lexical := input("lexical")
	if string(read(s.LexicalSearch(lexical))) != "[]" {
		t.Fatal("unmerged note appeared in main")
	}
	var result struct{ Rows [][]any }
	must(json.Unmarshal(read(s.Hybrid(input("hybrid"), input("values"))), &result))
	if len(result.Rows) != 2 || len(result.Rows[0]) != 3 || len(result.Rows[1]) != 3 ||
		result.Rows[0][0] != float64(102) || result.Rows[0][1] != "corrected" ||
		math.Abs(result.Rows[0][2].(float64)-1.0) > 1e-9 ||
		result.Rows[1][0] != float64(101) || result.Rows[1][1] != "original" ||
		math.Abs(result.Rows[1][2].(float64)-0.8) > 1e-9 {
		t.Fatalf("unexpected hybrid rows %v", result.Rows)
	}
	if _, err := s.Watch(input("small_watch"), []byte("[]")); err != Error(-12) {
		t.Fatalf("watch output limit: %v", err)
	}
	var seed struct {
		Token   uint64
		Initial []struct{ ID uint64 }
	}
	must(json.Unmarshal(read(s.Watch(input("ranked"), []byte("[]"))), &seed))
	if len(seed.Initial) != 1 || seed.Initial[0].ID != 101 {
		t.Fatalf("bad watch %v", seed)
	}
	if _, err := s.Watch(input("small_join"), []byte("[1]")); err != Error(-12) {
		t.Fatalf("join row limit: %v", err)
	}
	joined := read(s.Watch(input("join"), []byte("[1]")))
	check(joined, `"initial":[{"key":"west","total":{"count":1,"sum":1}}]`)
	var join struct{ Token uint64 }
	must(json.Unmarshal(joined, &join))
	var counts, trails struct{ Token, Initial uint64 }
	must(json.Unmarshal(read(s.Watch(input("count_join"), []byte("[1]"))), &counts))
	must(json.Unmarshal(read(s.Watch(input("trails"), []byte("[92]"))), &trails))
	if counts.Initial != 1 || trails.Initial != 0 {
		t.Fatal("wrong scalar count seed")
	}
	if string(read(s.Merge("draft"))) != "3" {
		t.Fatal("wrong merge revision")
	}
	for name, args := range map[string]string{"shared": "[92,91]", "grouped": "[1]"} {
		sql, err := os.ReadFile(filepath.Join(root, name+".sql"))
		must(err)
		if got := read(s.Query(string(sql), []byte(args))); string(got) != string(input(name+"_rows")) {
			t.Fatalf("unexpected %s query result %s", name, got)
		}
	}
	if page := read(s.Poll(join.Token, 1)); string(page) != string(input("join_page")) {
		t.Fatalf("bad join delta %s", page)
	}
	read(s.Unwatch(join.Token))
	if counts.Token == trails.Token {
		t.Fatal("join count and trail watches must use different tokens")
	}
	for token, name := range map[uint64]string{counts.Token: "count_page", trails.Token: "trail_page"} {
		if page := read(s.Poll(token, 1)); string(page) != string(input(name)) {
			t.Fatalf("bad %s: %s", name, page)
		}
		read(s.Unwatch(token))
	}
	if _, err := s.LexicalSearch(input("limited_text")); err != Error(-12) {
		t.Fatalf("lexical query budget: %v", err)
	}
	hits := read(s.LexicalSearch(lexical))
	check(hits, `[{"id":102,`)
	check(hits, `"text":"blue"`)
	if _, err := s.Poll(seed.Token, 0); err != Error(-1) {
		t.Fatalf("bad count: %v", err)
	}
	check(read(s.Poll(seed.Token, 1)), `"id":102`)
	read(s.Unwatch(seed.Token))
	if _, err := s.Poll(seed.Token, 1); err != Error(-1) {
		t.Fatalf("stale watch: %v", err)
	}
	check(read(s.StorageStats()), "descriptor_budget")
	check(read(s.AsOf(101, 2)), "original")
	if string(read(s.Remember(input("memory")))) != "4" {
		t.Fatal("wrong memory revision")
	}
	check(read(s.Recall(input("recall"))), "atlas")
	must(s.Close())
	reopened, err := store.Connect()
	must(err)
	defer reopened.Close()
	check(read(reopened.Changes(2, 1)), "corrected")
	read(reopened.Branch("reject", "base"))
	read(reopened.EditBranch("reject", input("reject"), false))
	if _, err := reopened.Merge("reject"); err != Error(-13) {
		t.Fatalf("conflicting merge: %v", err)
	}
	check(read(reopened.Diff("reject")), "rival")
	read(reopened.Discard("reject"))
	read(reopened.Discard("base"))
	read(reopened.RetainFrom(3))
	if _, err := reopened.Changes(2, 1); err != Error(-13) {
		t.Fatalf("expired feed: %v", err)
	}
	check(read(reopened.Changes(3, 1)), "atlas")
	fresh := read(reopened.Watch(input("ranked"), []byte("[]")))
	check(fresh, `"revision":4,"initial":[{"id":102,`)
	must(json.Unmarshal(fresh, &seed))
	read(reopened.Unwatch(seed.Token))
	if _, err := reopened.VectorSearch(input("limited")); err != Error(-12) {
		t.Fatalf("limited index: %v", err)
	}
	query := input("vector")
	check(read(reopened.VectorSearch(query)), `"cached":false,"hits":[{"id":101,`)
	check(read(reopened.VectorSearch(query)), `"cached":true`)
	if string(read(reopened.AppendGroups(input("groups")))) != "6" {
		t.Fatal("wrong append revision")
	}
	check(read(reopened.VectorSearch(query)), `"cached":false,"hits":[{"id":2001,`)
	check(read(reopened.Maintain()), `"auto_compact_faults":0`)
}
