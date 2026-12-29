package vein

import (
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
