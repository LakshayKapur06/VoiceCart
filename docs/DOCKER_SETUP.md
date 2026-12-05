# Windows / Docker setup and operation

The supported demo topology is a Windows browser, Docker Desktop with Linux
containers, one backend process and PostgreSQL/pgvector. `compose.yaml` pins the
database and Python base images. The optional voice build installs the pinned
speech runtimes. `compose.local.yaml` mounts verified speech models read-only and
configures the recorded Qwen/MiniLM identities. Ollama runs in a separate dedicated
container provisioned by `scripts/provision-ollama.ps1`. Its weights are stored
in the `voicecart-ollama-models` Docker Linux volume.

Use the README's commands from the repository root. `scripts/start.ps1` creates
fresh private secrets only when `.secrets` does not exist; it refuses to silently
replace missing members of an existing secret set. `init-db` is a separate
migration job. Normal startup checks schema but does not import products.

Profiles:

| Launcher | Effective files | Models / external calls |
|---|---|---|
| `-Profile structured` | `compose.yaml` | Structured browse/cart, no inference |
| `-Profile local` | base + `compose.local.yaml` | Qwen/MiniLM on local Ollama; Whisper/Piper files |
| `-Profile groq` | base + local + `compose.groq.yaml` | Groq intent with local Qwen fallback; local Whisper/Piper, no Deepgram key |
| `-Profile hybrid` | base + local + `compose.hybrid.yaml` | Explicit Groq/Deepgram preference; local fallback |

Docker CLI can be on PATH or at
`$env:LOCALAPPDATA/Programs/DockerDesktop/resources/bin/docker.exe`. Use that
absolute path if `docker` is not discovered. Check Docker Desktop is using Linux
containers. Never expose Ollama or PostgreSQL publicly for this demo.

```powershell
# If docker is not on PATH, substitute its full executable path.
docker compose -f compose.yaml -f compose.local.yaml ps
docker compose -f compose.yaml -f compose.local.yaml logs --tail 80 backend migrate
docker compose -f compose.yaml -f compose.local.yaml stop
docker start voicecart-local-models
docker stop voicecart-local-models
```

Stopping preserves the normal named PostgreSQL volume and downloaded models.
Do not use `down -v`, volume pruning or database resets as troubleshooting steps.
Migrations are forward, numbered and checksum checked; back up before upgrading.
Pin a release and test restoring that backup before changing a real deployment.

Application state: normal database volume `voicecart_postgres_data`, local model
volume `voicecart-ollama-models`, speech files `.local/models`, and secrets `.secrets`. Never put
these into Git/build context. The image copies only package/manifests. The backend
runs as UID 10001 with a read-only root filesystem and temporary `/tmp`.

An older installation that reads `.local/ollama` through a Windows bind mount
can stall while loading Qwen. Migrate the existing assets and preload the model
for a demo with `./scripts/provision-ollama.ps1 -MigrateWindowsStore -WarmIntent`.
The migration keeps the original files and stopped backup container. For an
already migrated system, run `./scripts/provision-ollama.ps1 -WarmIntent`
shortly before rehearsing. This separates initial model loading from the first
shopper turn. CPU prompt processing and generation can still be slow.

Verification owns separate randomly named containers with no persistent volume.
Its marker/cluster/port checks reject arbitrary databases. Restore tests create
and drop only a generated target inside that test service. The normal catalogue
and merchant carts are not verification fixtures.

First-run fixes: if credentials are unreadable, inspect Windows ACLs from the
account that created them; do not make them world-readable. If port 8080/11434
is occupied, inspect the owner process instead of stopping unrelated services.
Ollama model digest mismatch is a provisioning failure, not permission to weaken
verification. Ensure CPU/RAM/disk are sufficient for multi-GB model downloads.

Keep the academic demo loopback-only. Merchant mode requires an exact HTTPS
`VOICECART_PUBLIC_ORIGIN` and explicit `VOICECART_TRUSTED_PROXY_IPS`. The proxy
must overwrite `X-VoiceCart-Client-IP` from its authenticated upstream hop or
actual socket peer. Keep the application port private. Use bounded header and
buffered body reads with an absolute request-intake deadline and 2 MiB body cap
at ingress. Give receipt and cancellation routes a separate quota. Confirm these
controls on the chosen edge before routing any public traffic.

Run migrations with the schema owner. Provision a separate runtime login that
cannot create objects in `public`, join the schema owner role, administer roles
or bypass row-level security. Grant the runtime `CONNECT`, schema `USAGE`, the
needed table reads/writes, and usage of the event identity sequence. The scoped
import process needs database `TEMP` to stage its new catalogue. Keep the
backup login and privileges separate. Merchant startup rejects an owner or
elevated runtime credential and requires `sslmode=verify-full` for remote SQL.
Verify grants and backup/restore in disposable staging, and pin each tenant to
unique integration and admin credentials. The normal Compose profile remains a
development environment using its own local volume and secrets.
