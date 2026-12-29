package vein

/*
#include "../vein.h"
*/
import "C"

import (
	"strconv"
	"sync"
)

// Session serializes operations and result copying. Do not copy a Session.
// Create separate Snapshot handles for simultaneous reads. Always call Close.
type Session struct {
	mu sync.Mutex
	id C.uint64_t
}

func (s *Store) Connect() (*Session, error) {
	id := C.vein_v2_open(ptr(s.path), size(s.path))
	if err := status(id); err != nil {
		return nil, err
	}
	return &Session{id: C.uint64_t(id)}, nil
}

func (s *Session) call(op, arg uint64, data, args []byte) (C.int64_t, error) {
	n := C.vein_v2_call(s.id, C.uint64_t(op), C.uint64_t(arg), ptr(data), size(data), ptr(args), size(args), nil, 0)
	return n, status(n)
}
func (s *Session) command(op uint64, data, args []byte) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	_, err := s.call(op, 0, data, args)
	return err
}
func (s *Session) read(op, arg uint64, data, args []byte) ([]byte, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	n, err := s.call(op, arg, data, args)
	if err != nil {
		return nil, err
	}
	out := make([]byte, n)
	copied := C.vein_v2_call(s.id, C.VEIN_COPY, 0, nil, 0, nil, 0, ptr(out), size(out))
	if err := status(copied); err != nil {
		return nil, err
	}
	if copied != n {
		return nil, Error(-13)
	}
	return out, nil
}
func (s *Session) Close() error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.id == 0 {
		return nil
	}
	_, err := s.call(C.VEIN_CLOSE, 0, nil, nil)
	s.id = 0
	return err
}
func (s *Session) Snapshot() (*Session, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	n, err := s.call(C.VEIN_SNAPSHOT, 0, nil, nil)
	if err != nil {
		return nil, err
	}
	return &Session{id: C.uint64_t(n)}, nil
}
func (s *Session) Begin() error                  { return s.command(C.VEIN_BEGIN, nil, nil) }
func (s *Session) Stage(batch []byte) error      { return s.command(C.VEIN_STAGE, batch, nil) }
func (s *Session) Commit() error                 { return s.command(C.VEIN_COMMIT, nil, nil) }
func (s *Session) Rollback() error               { return s.command(C.VEIN_ROLLBACK, nil, nil) }
func (s *Session) Get(id uint64) ([]byte, error) { return s.read(C.VEIN_GET, id, nil, nil) }
func (s *Session) Query(sql string, args []byte) ([]byte, error) {
	return s.read(C.VEIN_QUERY, 0, []byte(sql), args)
}
func (s *Session) Cursor(sql string, args []byte) error {
	return s.command(C.VEIN_CURSOR, []byte(sql), args)
}
func (s *Session) Next(count uint64) ([]byte, error) { return s.read(C.VEIN_NEXT, count, nil, nil) }

// ReserveWrites preallocates bytes in the active WAL of an idle writer.
func (s *Session) ReserveWrites(size uint64) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	_, err := s.call(C.VEIN_RESERVE_WRITES, size, nil, nil)
	return err
}

// BeginOptimistic returns a token tied to this session until commit or rollback.
func (s *Session) BeginOptimistic() (uint64, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	n, err := s.call(C.VEIN_TX_BEGIN, 0, nil, nil)
	if err != nil {
		return 0, err
	}
	return uint64(n), nil
}
func (s *Session) OptimisticGet(token, id uint64) ([]byte, error) {
	return s.read(C.VEIN_TX_GET, token, strconv.AppendUint(nil, id, 10), nil)
}
func (s *Session) optimisticCommand(op, token uint64, data []byte) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	_, err := s.call(op, token, data, nil)
	return err
}
func (s *Session) OptimisticStage(token uint64, batch []byte) error {
	return s.optimisticCommand(C.VEIN_TX_STAGE, token, batch)
}
func (s *Session) OptimisticCommit(token uint64) error {
	return s.optimisticCommand(C.VEIN_TX_COMMIT, token, nil)
}
func (s *Session) OptimisticRollback(token uint64) error {
	return s.optimisticCommand(C.VEIN_TX_ROLLBACK, token, nil)
}
