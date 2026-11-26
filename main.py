
import socket
import threading
import time
from pathlib import Path

import paramiko

from houdini.ssh_server import HoudiniSSHServer
from houdini.shell import HoudiniShell
from houdini.telemetry import telemetry


HOST = "127.0.0.1"
PORT = 2222
MAX_CLIENTS = 10

HOST_KEY_PATH = Path("data/host_key")
HOST_KEY = paramiko.RSAKey.from_private_key_file(
    str(HOST_KEY_PATH)
)

client_slots = threading.BoundedSemaphore(MAX_CLIENTS)


def classify_command(command):
    """Classify commands using simple detection rules."""

    text = command.lower()

    if any(x in text for x in (
        "passwords.txt", ".env", "id_rsa",
        "/etc/shadow", "db-backup.sql"
    )):
        return "credential_or_sensitive_file_access"

    if any(x in text for x in (
        "wget ", "curl ", "chmod ",
        "crontab ", "authorized_keys"
    )):
        return "potential_staging_or_persistence"

    if any(x in text for x in (
        "whoami", "uname", "hostname",
        "id", "ps ", "ip ", "netstat"
    )):
        return "reconnaissance"

    return "general"


def handle_shell(channel, shell, transport, session_id):
    channel.settimeout(1.0)

    channel.sendall(
        b"Welcome to Ubuntu 22.04.5 LTS\r\n\r\n"
    )
    channel.sendall(shell.prompt().encode())

    buffer = ""
    previous_was_cr = False
    escape_sequence = False

    while transport.is_active() and not channel.closed:
        try:
            data = channel.recv(1024)

            if not data:
                break

            for char in data.decode(
                "utf-8", errors="replace"
            ):
                # Ignore simple ANSI escape sequences,
                # such as arrow-key input.
                if char == "\x1b":
                    escape_sequence = True
                    continue

                if escape_sequence:
                    if char.isalpha() or char == "~":
                        escape_sequence = False
                    continue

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
                                error=type(error).__name__
                            )
                            result = "bash: command failed"

                        telemetry.record(
                            session_id,
                            "command",
                            command=command,
                            category=category,
                            output_bytes=len(
                                (result or "").encode()
                            )
                        )

                        if result is None:
                            channel.sendall(b"logout\r\n")
                            return

                        if result:
                            output = result.replace(
                                "\n", "\r\n"
                            )
                            channel.sendall(
                                output.encode() + b"\r\n"
                            )

                    channel.sendall(
                        shell.prompt().encode()
                    )

                elif char in ("\x7f", "\x08"):
                    if buffer:
                        buffer = buffer[:-1]
                        channel.sendall(b"\b \b")

                elif char == "\x03":
                    buffer = ""
                    channel.sendall(
                        b"^C\r\n" +
                        shell.prompt().encode()
                    )

                elif char.isprintable():
                    if len(buffer) < 4096:
                        buffer += char
                        channel.sendall(
                            char.encode("utf-8")
                        )

        except socket.timeout:
            continue


def handle_client(client, address):
    session_id = telemetry.new_session()
    started = time.monotonic()
    transport = None

    source_ip, source_port = address[:2]

    telemetry.record(
        session_id,
        "connection",
        source_ip=source_ip,
        source_port=source_port
    )

    try:
        client.settimeout(20)

        transport = paramiko.Transport(client)
        transport.banner_timeout = 15
        transport.auth_timeout = 20
        transport.add_server_key(HOST_KEY)

        handler = HoudiniSSHServer(
            telemetry, session_id
        )

        transport.start_server(server=handler)

        telemetry.record(
            session_id,
            "handshake",
            client_version=transport.remote_version,
            inbound_cipher=transport.remote_cipher,
            outbound_cipher=transport.local_cipher,
            inbound_mac_algorithm=transport.remote_mac,
            outbound_mac_algorithm=transport.local_mac
        )

        channel = transport.accept(timeout=20)

        if channel is None:
            return

        deadline = time.monotonic() + 10

        while (
            not handler.shell_requested
            and transport.is_active()
            and time.monotonic() < deadline
        ):
            time.sleep(0.1)

        if not handler.shell_requested:
            return

        shell = HoudiniShell(
            username=handler.username or "root"
        )

        telemetry.record(
            session_id,
            "shell_started",
            username=shell.username
        )

        handle_shell(
            channel, shell, transport, session_id
        )

    except (paramiko.SSHException, OSError, EOFError) as error:
        telemetry.record(
            session_id,
            "connection_error",
            error_type=type(error).__name__,
            message=str(error)[:300]
        )

    finally:
        if transport:
            transport.close()

        client.close()

        telemetry.record(
            session_id,
            "session_end",
            duration_seconds=round(
                time.monotonic() - started, 2
            )
        )

        client_slots.release()


def start_server():
    with socket.socket(
        socket.AF_INET, socket.SOCK_STREAM
    ) as server:

        server.setsockopt(
            socket.SOL_SOCKET,
            socket.SO_REUSEADDR, 1
        )

        server.bind((HOST, PORT))
        server.listen(MAX_CLIENTS)

        print(
            f"[HOUDINI] Listening on {HOST}:{PORT}"
        )

        while True:
            client, address = server.accept()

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


if __name__ == "__main__":
    try:
        start_server()
    except KeyboardInterrupt:
        print("\n[HOUDINI] Shutting down")
