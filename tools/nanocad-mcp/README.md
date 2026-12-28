# nanoCAD СПДС MCP bridge prototype

This process implements a small MCP stdio server and forwards a strict allowlist
of semantic tools to the local `PRPR_APISTART_NC` HTTP API. It does not automate
the nanoCAD UI and it never accepts arbitrary endpoint paths or reflection calls.

## Run

Requires Python 3.10+ and an already-running nanoCAD API plugin. By default the
bridge targets `http://127.0.0.1:8734/api`; override it with
`NANOCAD_API_BASE=http://127.0.0.1:8737/api` for a test alias. Non-loopback URLs
are rejected.

Configure the MCP client to launch `python` with `server.py` as the script.
Standard output is reserved for line-delimited JSON-RPC messages; diagnostics go
to standard error. Use `python -m unittest test_server.py` from this directory
to run local bridge tests without nanoCAD.

## Write policy

Every mutation requires `confirm: true` in that tool call. Renumber defaults to
`dryRun: true`; applying it also requires `confirm: true`. A host timeout on a
write has unknown completion and the bridge does not retry automatically.
Object creation/erasure and generic `invoke` are intentionally absent.

The host plugin and drawing should be treated as single-threaded. Run one MCP
request at a time; the bridge does not queue batches or promise rollback.
