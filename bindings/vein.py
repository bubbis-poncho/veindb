"""Standard-library Python bindings to libvein.so with v1 calls and v2 sessions."""
import ctypes as c
import json


class Error(RuntimeError):
    def __init__(self, status):
        super().__init__(f"VeinDB status {status}")
        self.status = status


def _check(status):
    if status <= 0:
        raise Error(status)
    return status


class Store:
    def __init__(self, library, path):
        self.lib = c.CDLL(str(library))
        self.path = str(path).encode("utf-8")
        span = [c.c_char_p, c.c_size_t]
        out = [c.c_void_p, c.c_size_t]
        for op, args in {
            "version": [],
            "create": span,
            "batch": span * 2,
            "get": span + [c.c_uint64] + out,
            "query": span * 3 + out,
            "query_many": span * 3 + out,
        }.items():
            if op == "query_many" and not hasattr(self.lib, "vein_v1_query_many"):
                continue
            f = getattr(self.lib, f"vein_v1_{op}")
            f.argtypes = args
            f.restype = c.c_uint32 if op == "version" else c.c_int64
        if self.lib.vein_v1_version() != 1:
            raise RuntimeError("unsupported VeinDB ABI")

    def create(self):
        _check(self.lib.vein_v1_create(self.path, len(self.path)))

    def batch(self, *, vertices=(), edges=(), unlinks=()):
        payload = json.dumps(dict(vertices=vertices, edges=edges, unlinks=unlinks),
                             allow_nan=False).encode()
        _check(self.lib.vein_v1_batch(self.path, len(self.path), payload, len(payload)))

    def _read(self, fn, *args, capacity=512):
        buf = c.create_string_buffer(capacity)
        for _ in range(4):
            n = _check(fn(self.path, len(self.path), *args, buf, len(buf)))
            if n <= len(buf):
                return json.loads(buf.raw[:n])
            if n > 128 * 1024 * 1024:
                raise Error(-12)
            buf = c.create_string_buffer(n)
        raise Error(-13)

    def get(self, vertex_id):
        if type(vertex_id) is not int or not 0 <= vertex_id < 2**64:
            raise ValueError("vertex_id must be an unsigned 64-bit integer")
        return self._read(self.lib.vein_v1_get, vertex_id)

    def query(self, sql, args=()):
        stmt = sql.encode()
        bindings = json.dumps(args, allow_nan=False).encode()
        return self._read(self.lib.vein_v1_query, stmt, len(stmt), bindings, len(bindings))

    def query_many(self, sql, arg_sets):
        """Use one mapped read and one prepared SELECT per attempt."""
        stmt = sql.encode()
        bindings = json.dumps(arg_sets, allow_nan=False).encode()
        return self._read(self.lib.vein_v1_query_many, stmt, len(stmt), bindings, len(bindings),
                          capacity=max(512, 64 * min(4096, len(arg_sets))))

    def connect(self, *, options=None):
        """Open a persistent writer. Use as a context manager."""
        span = [c.c_char_p, c.c_size_t]
        self.lib.vein_v2_open.argtypes = span
        self.lib.vein_v2_open.restype = c.c_int64
        self.lib.vein_v2_call.argtypes = [c.c_uint64] * 3 + span * 2 + [c.c_void_p, c.c_size_t]
        self.lib.vein_v2_call.restype = c.c_int64
        if options is not None:
            data = _json(options)
            self.lib.vein_v2_open_with.argtypes = span * 2
            self.lib.vein_v2_open_with.restype = c.c_int64
            return Session(self.lib, _check(self.lib.vein_v2_open_with(
                self.path, len(self.path), data, len(data))))
        return Session(self.lib, _check(self.lib.vein_v2_open(self.path, len(self.path))))


class Session:
    """One writer or immutable reader. Give each optimistic client its own transaction."""

    def __init__(self, library, token):
        import threading
        self.lib, self.token = library, token
        self.lock = threading.RLock()
        self.generation = 0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        with self.lock:
            if self.token:
                try:
                    self._call(3)
                finally:
                    self.token = 0

    def _call(self, op, arg=0, data=b"", params=b""):
        if type(arg) is not int or not 0 <= arg < 2**64:
            raise ValueError("expected an unsigned 64-bit integer")
        with self.lock:
            if not self.token:
                raise Error(-1)
            out = c.create_string_buffer(512)
            n = _check(self.lib.vein_v2_call(self.token, op, arg, data, len(data),
                                               params, len(params), out, len(out)))
            if op < 20 and op not in (8, 9, 11, 15):
                return n
            if n > len(out):
                out = c.create_string_buffer(n)
                copied = _check(self.lib.vein_v2_call(self.token, 13, 0, None, 0, None, 0, out, n))
                if copied != n:
                    raise Error(-13)
            return json.loads(out.raw[:n])

    def snapshot(self):
        return Session(self.lib, self._call(12))

    def reserve_writes(self, size):
        """Reserve WAL bytes on an idle writer before starting transactions."""
        self._call(19, size)

    def optimistic(self):
        """Begin a pinned point transaction. Uncommitted work rolls back on scope exit."""
        return Optimistic(self, self._call(14))

    def begin(self):
        self._call(4)

    def stage(self, *, vertices=(), edges=(), unlinks=()):
        payload = json.dumps(dict(vertices=vertices, edges=edges, unlinks=unlinks),
                             allow_nan=False).encode()
        self._call(5, data=payload)

    def commit(self):
        self._call(6)

    def rollback(self):
        self._call(7)

    def get(self, vertex_id):
        return self._call(8, vertex_id)

    def query(self, sql, args=()):
        return self._call(9, data=sql.encode(), params=json.dumps(args, allow_nan=False).encode())

    def rows(self, sql, args=(), page_size=256):
        """Iterate in ascending ID order. Each connection supports one cursor."""
        if type(page_size) is not int or not 1 <= page_size <= 10000:
            raise ValueError("page_size must be between 1 and 10000")
        with self.lock:
            self._call(10, data=sql.encode(), params=json.dumps(args, allow_nan=False).encode())
            self.generation += 1
            cursor = self.generation
        while True:
            with self.lock:
                if self.generation != cursor:
                    raise Error(-13)
                rows = self._call(11, page_size)["rows"]
            yield from rows
            if len(rows) < page_size:
                break


    def storage_stats(self):
        return self._call(37)

    def maintain(self):
        return self._call(38)

    def append_groups(self, groups):
        return self._call(39, data=_json(groups))

    def vector_search(self, *, options, query, policy, max_bytes=67108864, max_examined=1000000):
        return self._call(40, data=_json(dict(options=options, query=query,
                                              policy=policy, max_bytes=max_bytes, max_examined=max_examined)))

    def lexical_search(self, *, config, query, filters=()):
        """Rank current main records and return hits with optional UTF-8 snippet spans."""
        return self._call(41, data=_json(dict(config=config, query=query, filters=filters)))

    def head(self):
        return self._call(20)

    def name_snapshot(self, name):
        return self._call(21, data=_name(name))

    def branch(self, name, base):
        return self._call(22, data=_name(name), params=_name(base))

    def edit_branch(self, name, *, vertices=(), edges=(), unlinks=(), deleted=(),
                    schema=None, cascade=False):
        delta = dict(batch=dict(vertices=vertices, edges=edges, unlinks=unlinks),
                     deleted=deleted, schema=schema)
        return self._call(23, int(cascade), _name(name), _json(delta))

    def diff(self, name):
        return self._call(24, data=_name(name))

    def compare(self, name):
        return self._call(25, data=_name(name))

    def merge(self, name):
        return self._call(26, data=_name(name))

    def discard(self, name):
        return self._call(27, data=_name(name))

    def hybrid(self, sql, values, *, options, label, branch="", **settings):
        request = dict(sql=sql, options=options, label=label, branch=branch, **settings)
        return self._call(28, data=_json(request), params=_json(values))

    def changes(self, after, count=64):
        """Read a page after a saved revision. Reseed on a retention conflict."""
        return self._call(29, after, _number(count))

    def watch(self, mode, *, args=(), **settings):
        """Watch rows, ranked, groups, join, count_join, trails, neighbors or vectors.

        For join, pass sql with a grouped SELECT and positional args.
        Close the watch or use a with block.
        """
        seed = self._call(30, data=_json(dict(mode=mode, **settings)), params=_json(args))
        return Watch(self, seed)

    def remember(self, **memory):
        return self._call(33, data=_json(memory))

    def recall(self, **query):
        return self._call(34, data=_json(query))

    def retain_from(self, revision):
        return self._call(35, revision)

    def as_of(self, vertex_id, revision):
        return self._call(36, revision, _number(vertex_id))


def _json(obj):
    return json.dumps(obj, allow_nan=False, separators=(",", ":")).encode()


def _number(value):
    if type(value) is not int or not 0 <= value < 2**64:
        raise ValueError("expected an unsigned 64-bit integer")
    return str(value).encode()


def _name(value):
    if not isinstance(value, str) or not value:
        raise ValueError("expected a nonempty reference name")
    return value.encode()


class Watch:
    """The initial result and subsequent incremental pages belong to one writer."""

    def __init__(self, owner, seed):
        self.owner = owner
        self.token = seed["token"]
        self.initial = seed["initial"]
        self.revision = seed["revision"]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def poll(self, count=64):
        with self.owner.lock:
            result = self.owner._call(31, self.token, _number(count))
            self.revision = result["revision"]
            return result

    def close(self):
        with self.owner.lock:
            if self.token and self.owner.token:
                self.owner._call(32, self.token)
            self.token = 0


class Optimistic:
    """One client's point reads and writes. The session serializes publication."""

    def __init__(self, owner, token):
        self.owner = owner
        self.token = token

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.token and self.owner.token:
            self.rollback()

    def get(self, vertex_id):
        if type(vertex_id) is not int or not 0 <= vertex_id < 2**64:
            raise ValueError("vertex_id must be an unsigned 64-bit integer")
        return self.owner._call(15, self.token, str(vertex_id).encode())

    def stage(self, *, vertices=(), edges=(), unlinks=()):
        payload = json.dumps(dict(vertices=vertices, edges=edges, unlinks=unlinks),
                             allow_nan=False).encode()
        self.owner._call(16, self.token, payload)

    def commit(self):
        self.owner._call(17, self.token)
        self.token = 0

    def rollback(self):
        self.owner._call(18, self.token)
        self.token = 0
