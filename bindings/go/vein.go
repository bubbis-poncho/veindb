// Package vein calls the path-scoped vein_v1_* symbols in libvein.so.
package vein

/*
#cgo LDFLAGS: -lvein
#include "../vein.h"
*/
import "C"

import (
	"fmt"
	"unsafe"
)

type Error int64

func (e Error) Error() string { return fmt.Sprintf("VeinDB status %d", int64(e)) }

type Store struct{ path []byte }

func New(path string) (*Store, error) {
	if C.vein_v1_version() != 1 {
		return nil, Error(-4)
	}
	return &Store{path: []byte(path)}, nil
}

func ptr(b []byte) *C.uint8_t { return (*C.uint8_t)(unsafe.Pointer(unsafe.SliceData(b))) }
func size(b []byte) C.size_t  { return C.size_t(len(b)) }
func status(r C.int64_t) error {
	if r <= 0 {
		return Error(r)
	}
	return nil
}

func (s *Store) Create() error {
	return status(C.vein_v1_create(ptr(s.path), size(s.path)))
}

func (s *Store) Batch(data []byte) error {
	return status(C.vein_v1_batch(ptr(s.path), size(s.path), ptr(data), size(data)))
}

func read(call func([]byte) C.int64_t) ([]byte, error) {
	b := make([]byte, 512)
	for i := 0; i < 4; i++ {
		n := call(b)
		if err := status(n); err != nil {
			return nil, err
		}
		if n > 128*1024*1024 {
			return nil, Error(-12)
		}
		if int(n) <= len(b) {
			return b[:int(n)], nil
		}
		b = make([]byte, int(n))
	}
	return nil, Error(-13)
}

func (s *Store) Get(id uint64) ([]byte, error) {
	return read(func(out []byte) C.int64_t {
		return C.vein_v1_get(ptr(s.path), size(s.path), C.uint64_t(id), ptr(out), size(out))
	})
}

func (s *Store) Query(sql string, args []byte) ([]byte, error) {
	text := []byte(sql)
	return read(func(out []byte) C.int64_t {
		return C.vein_v1_query(ptr(s.path), size(s.path), ptr(text), size(text), ptr(args), size(args), ptr(out), size(out))
	})
}
