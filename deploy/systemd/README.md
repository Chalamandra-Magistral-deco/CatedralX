# systemd deployment templates

The files ending in `.example` are templates, not installable units. They contain no host-specific user or filesystem paths.

Before installation, create a dedicated service account and state/config directories, then render the placeholders in `chalamandra-catedralx-dispatch.service.example`:

- `@SERVICE_USER@`: dedicated unprivileged Linux account that runs the dispatcher.
- `@SERVICE_GROUP@`: dedicated unprivileged Linux group for the dispatcher.
- `@CATEDRALX_ROOT@`: absolute path to the checked-out CatedralX repository.
- `@CONFIG_FILE@`: absolute path to a **root-owned, mode 0600** file containing `CHALAMANDRA_API_URL` and `CHALAMANDRA_CATEDRALX_JWT_SECRET`.
- `@STATE_DIR@`: absolute writable state directory. **Do NOT** place under `@CATEDRALX_ROOT@` or `/home/`. Suggested: `/var/lib/chalamandra/catedralx`.

Review the rendered unit and confirm that the account can read the checkout/configuration and write only to the state directory. Keep the Agents API bound to the intended local endpoint or explicitly configure the endpoint in the environment. Install the rendered service as `chalamandra-catedralx-dispatch.service`; install the timer template as `chalamandra-catedralx-dispatch.timer` only after that service exists.

Do not install these examples verbatim, and do not assume any former VM, username, home directory, or deployment provider still exists.

## Venous feedback (manual example only)

`chalamandra-catedralx-venous.service.example` + `chalamandra-catedralx-venous.timer.example` are templates, not installable units. Same placeholder rules as dispatch, plus:

- `@CONFIG_FILE@` must also contain `CHALAMANDRA_VENOUS_PUBLIC_KEY` (hex 64) for Ed25519 verification of Agents venous events. It must differ from `CHALAMANDRA_VERIFIER_PUBLIC_KEY`; there is no fallback to the verifier key.
- Without `CHALAMANDRA_VENOUS_PUBLIC_KEY`, or if it matches the verifier key, the service fails closed with `venous_key_config_invalid` before touching the ledger.
- Input: `@STATE_DIR@/impact_cycle.jsonl.venous.jsonl` (written by Agents, one signed JSON per line).
- Ledger: `@STATE_DIR@/impact_cycle.jsonl`.
- Script: `elite/bin/reconcile_venous_feedback.py` verifies each signature, then calls `registrar_evento` with `applied` / `skipped_idempotent` / `conflict`.
- Timer: `OnBootSec=3min`, `OnUnitActiveSec=60s`, `RandomizedDelaySec=7s`, `Persistent=true`. Install the timer only after the venous service exists.

Do not install these examples verbatim. `test.venous.jsonl` is a local, gitignored, unsigned fixture. It is not valid signed input.

## Recommended layout

```
/var/lib/chalamandra/catedralx/
  impact_cycle.jsonl
  dispatches.jsonl
/etc/chalamandra/catedralx.env  # root-owned, 0600, CHALAMANDRA_API_URL + JWT_SECRET
/opt/CatedralX/  # o checkout, read-only para @SERVICE_USER@
```
