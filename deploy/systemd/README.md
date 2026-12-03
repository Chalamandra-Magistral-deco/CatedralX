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

## Recommended layout

```
/var/lib/chalamandra/catedralx/
  impact_cycle.jsonl
  dispatches.jsonl
/etc/chalamandra/catedralx.env  # root-owned, 0600, CHALAMANDRA_API_URL + JWT_SECRET
/opt/CatedralX/  # o checkout, read-only para @SERVICE_USER@
```
