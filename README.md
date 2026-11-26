# Houdini

**An SSH honeypot for controlled deception and session-level activity recording.**

Houdini is a Python-based SSH service that presents a simulated Linux environment to connecting clients. It accepts interactive SSH sessions, responds to a defined set of shell commands, and records connection metadata, authentication attempts, and command activity in structured JSON Lines (JSONL) format.

The environment is deliberately simulated: shell commands are interpreted by Houdini rather than passed to the host operating system. Each interactive session receives its own in-memory virtual filesystem populated with synthetic files and credentials.

Houdini is intended for local security laboratories, demonstration, and controlled analysis. **The current configuration is not hardened for direct exposure to untrusted public networks.**

## Features

- **SSH service:** Encrypted SSH transport implemented with [Paramiko](https://www.paramiko.org/), including password authentication and interactive shell sessions.
- **Simulated Linux shell:** Responses for common identity, navigation, file, process, network, and service commands.
- **Session-isolated filesystem:** In-memory directories and files created separately for each shell session.
- **Deception content:** Synthetic configuration files, deployment notes, credentials, and database backup material.
- **Structured telemetry:** Timestamped JSONL events with session IDs, source addresses, authentication outcomes, commands, and session durations.
- **Basic activity classification:** Keyword-based labels for reconnaissance, sensitive-file references, and potential staging or persistence activity.
- **Persistent SSH identity:** A generated host key is reused between launches when the application data directory is retained; its SHA-256 fingerprint is shown at startup.
- **Container support:** Docker image based on Python 3.13, configured to run as an unprivileged user.

## Requirements

Choose one of the following:

- **Docker:** Docker Engine or Docker Desktop with Linux container support.
- **Python:** Python 3.13 and `pip` for a local installation.

An SSH client such as OpenSSH is required to connect to the service.

## Installation

### Docker (recommended)

Clone the repository and build the image:

```bash
git clone https://github.com/enkidudev/Houdini.git
cd Houdini
docker build -t houdini:latest .
```

Start Houdini with a persistent data volume and a loopback-only published port:

```bash
docker volume create houdini-data

docker run -d \
  --name houdini \
  --restart unless-stopped \
  --read-only \
  --tmpfs /tmp:rw,size=16m \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --memory 256m \
  --cpus 0.5 \
  --pids-limit 64 \
  -p 127.0.0.1:2222:2222 \
  -e HOUDINI_HOST=0.0.0.0 \
  -v houdini-data:/app/data \
  houdini:latest
```

The port is accessible only from the machine running Docker. Inside the container, Houdini listens on all container interfaces so Docker can forward the published port.

Inspect startup output:

```bash
docker logs houdini
```

A successful start reports the SSH host-key fingerprint and the listening address.

> **Windows PowerShell:** The multiline `docker run` example uses Unix-style line continuations. In PowerShell, enter it on one line or replace each trailing `\` with a PowerShell backtick (`` ` ``).

### Python

```bash
git clone https://github.com/enkidudev/Houdini.git
cd Houdini
python -m venv .venv
```

Activate the environment:

```bash
# Linux / macOS
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Install dependencies and start the service:

```bash
python -m pip install -r requirements.txt
python main.py
```

The Python installation defaults to `127.0.0.1:2222`. On first launch, Houdini generates a private SSH host key under `data/`.

## Connecting

From the machine running Houdini:

```bash
ssh -o PubkeyAuthentication=no -p 2222 root@127.0.0.1
```

**Current demonstration credentials:**

| Field | Value |
| --- | --- |
| Username | `root` |
| Password | `admin123` |

These are fixed, synthetic credentials in the current implementation. They are not suitable as a security control. They should be replaced with configurable deception credentials before a broader deployment.

After connecting, try:

```text
whoami
uname -a
pwd
ls -a /root
cat /root/passwords.txt
cat /home/deploy/app/.env
ps aux
ip a
history
exit
```

Houdini returns simulated output. It does not invoke these commands on the underlying machine.

### SSH host-key verification

Houdini generates an RSA SSH host key on its first run and prints an OpenSSH-compatible SHA-256 fingerprint at startup. Verify this fingerprint before accepting a new key in your SSH client.

To read the fingerprint from a running container:

```bash
docker exec houdini python -m houdini.fingerprint
```

The data volume keeps the key stable across ordinary container restarts. Removing the volume or replacing the host key changes the SSH identity and causes a host-key warning on previously connected clients. Treat unexpected changes as a condition requiring verification; do not disable host-key checking.

## Telemetry

Events are appended to `data/events.jsonl` using one JSON object per line. Each record includes a UTC timestamp, a session identifier, an event type, and event-specific fields.

Recorded event types include:

| Event | Information recorded |
| --- | --- |
| `connection` | Client IP address and source port |
| `authentication` | Username, attempt number, authentication method, outcome, and password length |
| `handshake` | Client SSH version and negotiated algorithms |
| `shell_started` | Interactive shell initialization and username |
| `command` | Entered command, rule-based category, and output size |
| `bait_interaction` | Command containing a monitored sensitive-file reference |
| `session_timeout` | Inactivity timeout |
| `session_end` | Session duration |

Houdini does **not** store submitted plaintext SSH passwords in authentication telemetry. Commands entered after login **are** recorded and could themselves contain sensitive text; handle logs accordingly.

The `bait_interaction` event indicates a keyword match in a command, **not proof that the referenced file was successfully read**. Detection categories are intended for preliminary triage, not definitive attribution.

To inspect recent container events:

```bash
docker exec houdini python -c "from pathlib import Path; p=Path('/app/data/events.jsonl'); print('\n'.join(p.read_text().splitlines()[-20:]) if p.exists() else 'No events recorded')"
```

For a local Python installation, inspect `data/events.jsonl` directly.

## Configuration

The server reads these environment variables:

| Variable | Default | Description |
| --- | --- | --- |
| `HOUDINI_HOST` | `127.0.0.1` | Interface address for the SSH listener |
| `HOUDINI_PORT` | `2222` | TCP listening port |

The current application sets the maximum number of concurrent clients to **10**, the maximum interactive command length to **4,096 characters**, and the shell inactivity timeout to **1,800 seconds** in `main.py`.

The authentication username and password are currently defined directly in `houdini/ssh_server.py`, rather than through environment variables.

## Project structure

```text
Houdini/
├── Dockerfile            # Container build and runtime configuration
├── main.py               # TCP listener, SSH sessions, command processing
├── requirements.txt      # Python dependencies
├── houdini/
│   ├── __init__.py
│   ├── ssh_server.py      # SSH authentication and channel requests
│   ├── shell.py           # Simulated Linux command interpreter
│   ├── filesystem.py      # In-memory virtual filesystem
│   ├── bait.py            # Synthetic deception files
│   ├── telemetry.py       # JSONL event recording
│   ├── bootstrap.py       # Host-key initialization and fingerprint output
│   └── fingerprint.py     # Host-key fingerprint inspection command
└── data/                 # Generated at runtime; excluded from Git
    ├── host_key          # Private SSH host key
    └── events.jsonl      # Recorded security events
```

The `data/` directory is runtime state and must not be committed. In Docker, mount `/app/data` on a persistent volume to retain the server identity and event records.

## Operational commands

```bash
# Display logs
docker logs --tail 50 houdini

# Follow application output
docker logs -f houdini

# Stop and restart
docker stop houdini
docker start houdini

# Remove the container while keeping the named data volume
docker stop houdini
docker rm houdini
```

To apply changes to the application, rebuild the image and recreate the container using the installation command. Preserve the `houdini-data` volume to retain its SSH identity and logs.

## Security considerations and limitations

Houdini is a **low-interaction deception service** with a simulated shell, not a complete Linux operating system or a production SSH server.

- **Local deployment by default:** Publish the Docker port on `127.0.0.1` for development and demonstrations. Broader exposure requires a separate network isolation and hardening review.
- **Fixed demonstration credentials:** The current code authenticates a single synthetic account. Do not reuse an actual password or treat this authentication mechanism as access control for sensitive resources.
- **No host command execution by design:** Supported shell commands operate on simulated data. Unrecognized commands return a shell-style error.
- **Partial shell emulation:** Pipelines, arbitrary executables, complex shell syntax, file deletion, and many terminal control sequences are not fully supported.
- **In-memory session state:** Changes to the virtual filesystem are not preserved between interactive sessions.
- **Basic detections:** Command classification uses keyword matching and may generate false positives or miss equivalent behavior.
- **Log sensitivity:** Source IPs and entered commands are recorded. Define retention and access restrictions appropriate to the deployment.
- **Operational limits:** The current implementation has basic concurrency, input-length, and inactivity limits, but lacks comprehensive abuse testing, resource accounting, and external network controls.
- **Container isolation:** Running without Linux capabilities, with a read-only image filesystem, and as a non-root user reduces exposure but does not make a container equivalent to a virtual machine.

Run Houdini only in environments where you control the listening interface, network access, and captured data.

## Release

Official releases are available on the [GitHub Releases page](https://github.com/enkidudev/Houdini/releases). The product name remains **Houdini**; release tags identify published source snapshots.

## License

No license file is included in the repository at the time of writing. Until a license is added, the repository's public availability should not be interpreted as granting unrestricted rights to reuse, modify, or redistribute its code.
