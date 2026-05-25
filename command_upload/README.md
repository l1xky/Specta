# command_upload

When an admin uploads a new checker file, this package turns it into a working gate folder.

**What happens**
1. Admin picks a name (`stripe`) and uploads a `.py` with a `check_*` function (not `api.py`).
2. Parser finds `check_<name>` or any `check_*` that takes a card arg; notes extras like proxy/timeout.
3. Validator runs it once with a dummy card so we know it does not explode on import.
4. Generator writes `commands/<name>/api.py` that wraps the checker.

**On disk**
- `commands/<name>/checker.py` — your upload
- `commands/<name>/api.py` — thin wrapper
- `single.py` / `mass.py` — hook into the shared runner (auto-created)

**Checker rules**
- At least one `check_*` function with a card parameter.
- Optional facilities: proxy, timeout, session, headers (shown in admin when editing the gate).
