# addcmd admin guide

Use this before approving any new checker upload.

## do not add these patterns

- no `print(...)` spam in checker code
- no hardcoded creds, tokens, cookies, or keys
- no `.strip()` / `.split()` on values that can be `None` without guards
- no blind indexing like `x.split("|")[3]` without len checks
- no global side effects at import time (network calls, file writes, loops)
- no infinite loops or very long sleeps
- no writing debug dumps unless behind a flag
- no broad `except:` that hides real errors

## required checker shape

- function must be `check_*`
- first arg must be card string
- if proxy is supported, accept `proxy=None`
- return a string result (or tuple/dict consistently)
- always fail with clear error strings, not traceback text

## safety checks before merge

- run validator once and confirm `valid` is true
- ensure `last_lines` is meaningful (not empty / not noisy)
- verify checker works with `proxy=None` and with real proxy
- remove temporary test logs and debug files

## common fail in current uploads

`ERROR: 'NoneType' object has no attribute 'strip'`

Cause: checker gets `proxy=None` from validator, then does `proxy.strip()` (directly or via helper).  
Fix: guard `None` first, e.g. return `None` or skip proxy parsing when missing.
