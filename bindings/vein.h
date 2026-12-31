#ifndef VEIN_V1_H
#define VEIN_V1_H
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* v1 reserves the vein_v1_* symbols and numeric status values permanently.
   All input spans are UTF-8 bytes with explicit length, without terminators.
   No pointer is retained. Non-empty spans require valid accessible memory.
   Writable spans must be disjoint from all other spans. NULL,0 is valid.
   Each call owns a fresh database handle and closes it before returning.
   Independent calls may observe different commits. */
enum vein_status {
    VEIN_OK = 1, VEIN_TRAP = 0, VEIN_INVALID = -1,
    VEIN_EXISTS = -2, VEIN_MISSING_STORE = -3, VEIN_FORMAT = -4,
    VEIN_NOT_FOUND = -5, VEIN_DUPLICATE = -6, VEIN_MISSING_VERTEX = -7,
    VEIN_LOCKED = -8, VEIN_CORRUPT = -9, VEIN_COMMIT_UNKNOWN = -10,
    VEIN_POISONED = -11, VEIN_LIMIT = -12, VEIN_CONFLICT = -13,
    VEIN_STORAGE = -14
};

uint32_t vein_v1_version(void);
/* Create a new directory or commit one atomic JSON Batch. Return VEIN_OK
   or a nonpositive status. Reconcile write errors before retrying. */
int64_t vein_v1_create(const uint8_t *path, size_t path_len);
int64_t vein_v1_batch(const uint8_t *path, size_t path_len,
                       const uint8_t *spec, size_t spec_len);
/* Get and query return a positive UTF-8 JSON byte count or nonpositive
   status. When count exceeds capacity, out is untouched. Resize and retry.
   Successful output has no trailing NUL. SQL args must be a JSON array. */
int64_t vein_v1_get(const uint8_t *path, size_t path_len, uint64_t id,
                     uint8_t *out, size_t capacity);
int64_t vein_v1_query(const uint8_t *path, size_t path_len,
                       const uint8_t *sql, size_t sql_len,
                       const uint8_t *args, size_t args_len,
                       uint8_t *out, size_t capacity);
/* Mapped read. Prepare a single-source SELECT once for 1-4096 arrays of args. */
int64_t vein_v1_query_many(const uint8_t *path, size_t path_len,
                       const uint8_t *sql, size_t sql_len,
                       const uint8_t *args, size_t args_len,
                       uint8_t *out, size_t capacity);

/* v2 sessions. Successful open and snapshot return an opaque positive ID.
   Close each ID once. Concurrent use of the same handle returns VEIN_LOCKED.
   A snapshot is an independent, read-only copy of committed vertices.
   GET reads staged changes. QUERY/CURSOR require an idle writer or QUERY
   can use a snapshot. STAGE takes v1 batch JSON. SQL takes v1 arguments.
   NEXT takes page size in arg (1..10000), GET takes ID. A new CURSOR
   replaces the old one. NEXT after a commit reports conflict.
   GET, QUERY and NEXT return a byte count. If capacity was insufficient,
   call COPY before any other operation to retrieve that exact result.
   TX_BEGIN returns a positive optimistic transaction ID under this writer.
   Pass it in arg for TX_GET (decimal vertex ID in input), TX_STAGE (batch in
   input), TX_COMMIT and TX_ROLLBACK. TX_GET uses the GET result protocol.
   Successful commit or rollback retires the ID. On VEIN_CONFLICT roll back
   and restart from a fresh view. Serialize each request and its COPY on
   the writer. Closing the writer aborts all outstanding transactions.
   RESERVE_WRITES takes 1..8388608 bytes in arg on an idle writer only.
   After write I/O errors close and reconcile. */
enum vein_op {
    VEIN_CLOSE=3, VEIN_BEGIN=4, VEIN_STAGE=5, VEIN_COMMIT=6,
    VEIN_ROLLBACK=7, VEIN_GET=8, VEIN_QUERY=9, VEIN_CURSOR=10,
    VEIN_NEXT=11, VEIN_SNAPSHOT=12, VEIN_COPY=13,
    VEIN_TX_BEGIN=14, VEIN_TX_GET=15, VEIN_TX_STAGE=16,
    VEIN_TX_COMMIT=17, VEIN_TX_ROLLBACK=18, VEIN_RESERVE_WRITES=19,
    /* Idle writer operations return JSON using the same COPY protocol as GET.
       See bindings/WORKFLOWS.md for request and response schemas. */
    VEIN_HEAD=20, VEIN_NAME_SNAPSHOT=21, VEIN_BRANCH=22,
    VEIN_EDIT_BRANCH=23, VEIN_DIFF=24, VEIN_COMPARE=25,
    VEIN_MERGE=26, VEIN_DISCARD=27, VEIN_HYBRID=28,
    /* WATCH modes: rows, ranked, groups, join, neighbors, vectors.
       For join, send a grouped SELECT in sql and positional values in args. */
    VEIN_CHANGES=29, VEIN_WATCH=30, VEIN_POLL=31, VEIN_UNWATCH=32,
    VEIN_REMEMBER=33, VEIN_RECALL=34, VEIN_RETAIN=35, VEIN_AS_OF=36,
    VEIN_STORAGE_STATS=37, VEIN_MAINTAIN=38, VEIN_APPEND_GROUPS=39, VEIN_VECTOR_SEARCH=40,
    VEIN_LEXICAL_SEARCH=41
};
int64_t vein_v2_open_with(const uint8_t *path, size_t path_len, const uint8_t *options, size_t options_len);
int64_t vein_v2_open(const uint8_t *path, size_t path_len);
int64_t vein_v2_call(uint64_t handle, uint64_t op, uint64_t arg,
                      const uint8_t *input, size_t input_len,
                      const uint8_t *args, size_t args_len,
                      uint8_t *out, size_t capacity);

#ifdef __cplusplus
}
#endif
#endif
