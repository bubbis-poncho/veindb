# VeinDB Python wheel

Build once on Linux x86-64 using the pinned Blood toolchain. The wheel
contains the Python client and its matching shared library. Use a target
machine with a compatible libc and CPU.

```sh
work=$(mktemp -d)
blood pkg fetch
blood --frozen build vein_abi --release --emit cdylib -o "$work/libvein.so"
scripts/wheel "$work/libvein.so" "$work/dist"
scripts/wheel-check "$work/libvein.so"
```

Copy the resulting wheel to the application machine. With Python 3.9+
and pip in a fresh virtual environment, install it offline.

```sh
python3 -m pip install --no-index ./veindb-0.4.0-py3-none-linux_x86_64.whl
```

```python
import veindb

with veindb.open("./notes", create=True) as db:
    db.remember(stream=100, id=1, key="location", body="Meet in Oslo",
                source="invitation", valid_from=1)

with veindb.open("./notes") as db:
    print(db.recall(stream=100, text="meet", at=1)["hits"])
```

Use a fresh directory with `create=True`. A session owns its store until
context exit. Run the two examples from the checkout after installation.

```sh
python3 bindings/python/recall.py
python3 bindings/python/proposal.py
```

[Preview a proposal](proposal.py) uses a branch to change a workshop
location and its organizer. It searches the proposed graph, checks the diff,
reopens the store, merges the proposal and polls a watch for the result.
[Lexical search](../WORKFLOWS.md#lexical-search) finds the new location
on main only after the merge.
See also the [memory correction example](recall.py),
[recall semantics](../../docs/MEMORY.md) and [session API](../README.md).

The wheel check installs into a disposable directory and runs both examples
in an isolated interpreter without `LD_LIBRARY_PATH`. Minimal runner images
without pip exercise only the unpacked contents and report that distinction.
