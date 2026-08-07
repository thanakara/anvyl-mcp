## 2. `runner`

A dispatcher that executes a `ToolEntry`'s function either directly (fastpath) or in an isolated subprocess with a timeout (safepath), based on `entry.sandbox`.

### Logic

+ `_worker` — the function that actually runs ***inside*** the child process. It never raised out of the subprocess boundary: any exception is caught and turned into a dict payload `{"ok": False, "error": ...}` shipped back through the queue.

+ `_run_in_subprocess` — spins up a fresh `Process` + `Queue` *per call*. Each sandboxed call pays full process-spawn cost, but in exchange gets total isolation. The timetout logic is worth pausing on:
    - `result_queue.get(timeout)` blocks up to `timeout` seconds waiting for the worker to `put()`.
    - If it times out, `proc.terminate()` sends SIGTERM, then `proc.join()` waits for the process to die.
    On success, `proc.join(timeout=5)` is just a cleanup wait (reap the finished child) — it's not on the critical path since the queue `put()` already confirmed the worker finished.

+ `_run_direct` — no isolation at all, just a try/except around a plain call. Errors are stringified inline rather than raised, <u>keeping the return contract identical</u> between both paths.

+ `run` — the only function other modules should call. A thin if/else on `entry.sandbox`, meaning the *tool author* decides isolation level via decorator in `registry.py`, not the caller.