# JSONL append locking — operational notes

## Runtime contract

`append_once` uses POSIX `fcntl.flock` on a sidecar file named
`<ledger>.lock`. The lock covers duplicate detection, append, flush and
`fsync`. The sidecar is intentionally persistent: deleting a lock file while
another process may have it open can create separate lock inodes and defeat
mutual exclusion. Runtime lock files are excluded from Git by `.gitignore`
(`*.jsonl.lock`).

## Platform support

The current implementation is POSIX-only. Linux GitHub Actions runners are
supported. If `fcntl` is unavailable, ledger writes fail closed with
`RuntimeError`; do not interpret this as an empty ledger or bypass the lock.
On Windows, use a separately reviewed cross-platform locking implementation
before running any pipeline that writes the ledger. macOS provides `fcntl`
and is supported by the OS primitive, subject to the same filesystem caveats.

## Distributed writers

A filesystem lock coordinates only cooperating processes that share the same
filesystem and lock inode. It does not coordinate separate GitHub-hosted
runners. Workflows that publish generated ledger data must therefore serialize
through the shared GitHub Actions concurrency group and use non-fast-forward
push rejection followed by a fresh checkout/reset and recomputation from the
latest `main`. Never rebase or force-push stale generated JSONL over newer
ledger history.

## Testing

The concurrency regression test synchronizes eight workers with a process
barrier and delays each worker's read while it is inside the append critical
section. This deliberately creates contention; a read-then-append implementation
without an effective lock should produce duplicate records and fail the test.
