
import os
import socket
import threading
import time

import paramiko

from houdini.bootstrap import bootstrap
from houdini.ssh_server import HoudiniSSHServer
from houdini.shell import HoudiniShell
from houdini.telemetry import telemetry


# ==========================================
# HOUDINI - CONFIGURATION
# ==========================================

HOST = os.getenv("HOUDINI_HOST", "127.0.0.1")
PORT = int(os.getenv("HOUDINI_PORT", "2222"))

MAX_CLIENTS = 10
MAX_COMMAND_LENGTH = 4096
SESSION_TIMEOUT = 1800

# Automatically generate or load the persistent
# SSH host key and display its SHA256 fingerprint.
HOST_KEY = bootstrap()

client_slots = threading.BoundedSemaphore(MAX_CLIENTS)


# ==========================================
# ATTACK CLASSIFICATION
# ==========================================

def classify_command(command):
    """Classify attacker commands using detection rules."""

    text = command.lower()

    sensitive_files = (
        "passwords.txt",
        ".env",
        "id_rsa",
        "/etc/shadow",
        "db-backup.sql",
        "authorized_keys"
    )

    persistence_commands = (
        "wget ",
        "curl ",
        "chmod ",
        "crontab ",
        "systemctl enable",
        "useradd ",
        "sudo "
    )

    reconnaissance_commands = (
        "whoami",
        "uname",
        "hostname",
        "id",
        "ps ",
        "ip ",
        "netstat",
        "ss ",
        "find ",
        "ls "
    )

    if any(item in text for item in sensitive_files):
        return "sensitive_file_access"

    if any(item in text for item in persistence_commands):
        return "potential_staging_or_persistence"

    if any(item in text for item in reconnaissance_commands):
        return "reconnaissance"

    return "general"


# ==========================================
# INTERACTIVE SSH SHELL
# ==========================================

def handle_shell(channel, shell, transport, session_id):
    """Handle an interactive, simulated Linux terminal."""

    channel.settimeout(1.0)

    channel.sendall(
        b"Welcome to Ubuntu 22.04.5 LTS\r\n"
        b"\r\n"
    )

    channel.sendall(
        shell.prompt().encode("utf-8")
    )

    buffer = ""
    previous_was_cr = False
    escape_sequence = False

    # Tracks inactivity rather than total session age.
    last_activity = time.monotonic()

    while transport.is_active() and not channel.closed:

        if time.monotonic() - last_activity > SESSION_TIMEOUT:
            telemetry.record(
                session_id,
                "session_timeout",
                reason="inactivity"
            )

            channel.sendall(
                b"\r\nSession timed out.\r\n"
            )
            break

        try:
            data = channel.recv(1024)

            if not data:
                break

            last_activity = time.monotonic()

            for char in data.decode(
                "utf-8",
                errors="replace"
            ):

                # ----------------------------------
                # Terminal escape sequences
                # ----------------------------------

                if char == "\x1b":
                    escape_sequence = True
                    continue

                if escape_sequence:
                    if char.isalpha() or char == "~":
                        escape_sequence = False
                    continue

                # ----------------------------------
                # Handle Enter
                # ----------------------------------

                if char == "\n" and previous_was_cr:
                    previous_was_cr = False
                    continue

                previous_was_cr = char == "\r"

                if char in ("\r", "\n"):

                    channel.sendall(b"\r\n")

                    command = buffer.strip()
                    buffer = ""

                    if command:

                        category = classify_command(command)

                        try:
                            result = shell.execute(command)

                        except Exception as error:

                            telemetry.record(
                                session_id,
                                "shell_error",
                                error_type=type(error).__name__
                            )

                            result = "bash: command failed"

                        # Record the command and its classification.
                        telemetry.record(
                            session_id,
                            "command",
                            command=command,
                            category=category,
                            output_bytes=len(
                                (result or "").encode("utf-8")
                            )
                        )

                        # Track potential bait interaction.
                        if category == "sensitive_file_access":
                            telemetry.record(
                                session_id,
                                "bait_interaction",
                                command=command
                            )

                        # Exit the interactive session.
                        if result is None:
                            channel.sendall(b"logout\r\n")
                            return

                        # Send simulated command output.
                        if result:
                            output = result.replace(
                                "\n",
                                "\r\n"
                            )

                            channel.sendall(
                                output.encode("utf-8") + b"\r\n"
                            )

                    channel.sendall(
                        shell.prompt().encode("utf-8")
                    )

                # ----------------------------------
                # Backspace
                # ----------------------------------

                elif char in ("\x7f", "\x08"):

                    if buffer:
                        buffer = buffer[:-1]
                        channel.sendall(b"\b \b")

                # ----------------------------------
                # Ctrl+C
                # ----------------------------------

                elif char == "\x03":

                    buffer = ""

                    channel.sendall(
                        b"^C\r\n" +
                        shell.prompt().encode("utf-8")
                    )

                # ----------------------------------
                # Printable characters
                # ----------------------------------

                elif char.isprintable():

                    if len(buffer) < MAX_COMMAND_LENGTH:
                        buffer += char

                        channel.sendall(
                            char.encode("utf-8")
                        )

        except socket.timeout:
            continue


# ==========================================
# CLIENT CONNECTION HANDLER
# ==========================================

def handle_client(client, address):
    """Handle one SSH connection independently."""

    session_id = telemetry.new_session()
    started = time.monotonic()

    transport = None
    channel = None

    source_ip, source_port = address[:2]

    telemetry.record(
        session_id,
        "connection",
        source_ip=source_ip,
        source_port=source_port
    )

    try:
        client.settimeout(20)

        # Create the SSH transport.
        transport = paramiko.Transport(client)

        transport.banner_timeout = 15
        transport.auth_timeout = 20

        # Use Houdini's persistent server identity.
        transport.add_server_key(HOST_KEY)

        # Custom authentication and channel handler.
        handler = HoudiniSSHServer(
            telemetry,
            session_id
        )

        transport.start_server(
            server=handler
        )

        # Record SSH handshake metadata.
        telemetry.record(
            session_id,
            "handshake",
            client_version=transport.remote_version,
            inbound_cipher=transport.remote_cipher,
            outbound_cipher=transport.local_cipher,
            inbound_mac_algorithm=transport.remote_mac,
            outbound_mac_algorithm=transport.local_mac
        )

        # Wait for the client to open an SSH channel.
        channel = transport.accept(timeout=20)

        if channel is None:
            telemetry.record(
                session_id,
                "channel_timeout"
            )
            return

        # Wait for an interactive shell request.
        deadline = time.monotonic() + 10

        while (
            not handler.shell_requested
            and transport.is_active()
            and time.monotonic() < deadline
        ):
            time.sleep(0.1)

        if not handler.shell_requested:
            telemetry.record(
                session_id,
                "shell_request_timeout"
            )
            return

        # Every session gets its own virtual filesystem.
        shell = HoudiniShell(
            username=handler.username or "root"
        )

        telemetry.record(
            session_id,
            "shell_started",
            username=shell.username
        )

        handle_shell(
            channel,
            shell,
            transport,
            session_id
        )

    except (
        paramiko.SSHException,
        OSError,
        EOFError
    ) as error:

        telemetry.record(
            session_id,
            "connection_error",
            error_type=type(error).__name__,
            message=str(error)[:300]
        )

    except Exception as error:

        telemetry.record(
            session_id,
            "unexpected_error",
            error_type=type(error).__name__
        )

    finally:

        if channel is not None:
            channel.close()

        if transport is not None:
            transport.close()

        client.close()

        telemetry.record(
            session_id,
            "session_end",
            duration_seconds=round(
                time.monotonic() - started,
                2
            )
        )

        client_slots.release()


# ==========================================
# TCP LISTENER
# ==========================================

def start_server():
    """Start Houdini's TCP and SSH listener."""

    with socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM
    ) as server:

        server.setsockopt(
            socket.SOL_SOCKET,
            socket.SO_REUSEADDR,
            1
        )

        server.bind((HOST, PORT))
        server.listen(MAX_CLIENTS)

        print("=" * 48)
        print("              HOUDINI")
        print("       SSH Deception Honeypot")
        print("=" * 48)

        print(f"[HOUDINI] Listening on {HOST}:{PORT}")
        print(f"[HOUDINI] Maximum clients: {MAX_CLIENTS}")
        print("[HOUDINI] Telemetry enabled")
        print("[HOUDINI] Virtual Linux environment ready")
        print("=" * 48)

        while True:

            client, address = server.accept()

            # Limit simultaneous connections.
            if not client_slots.acquire(blocking=False):

                client.close()
                continue

            thread = threading.Thread(
                target=handle_client,
                args=(client, address),
                daemon=True
            )

            try:
                thread.start()

            except Exception:
                client_slots.release()
                client.close()
                raise


# ==========================================
# APPLICATION ENTRY POINT
# ==========================================

if __name__ == "__main__":

    try:
        start_server()

    except KeyboardInterrupt:
        print("\n[HOUDINI] Shutting down")

    except OSError as error:
        print(f"[HOUDINI] Listener error: {error}")
