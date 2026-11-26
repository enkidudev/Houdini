
import socket
import time
import paramiko

from houdini.ssh_server import HoudiniSSHServer
from houdini.shell import HoudiniShell


HOST = "127.0.0.1"
PORT = 2222

HOST_KEY = paramiko.RSAKey.from_private_key_file(
    "data/host_key"
)


def handle_shell(channel, shell, transport):
    """Process commands inside the fake Linux shell."""

    channel.settimeout(1.0)

    channel.sendall(
        b"Welcome to Ubuntu 22.04.5 LTS\r\n\r\n"
    )

    channel.sendall(shell.prompt().encode("utf-8"))

    buffer = ""
    previous_was_cr = False

    while transport.is_active() and not channel.closed:
        try:
            data = channel.recv(1024)

            if not data:
                break

            print(f"[DEBUG] Received: {data!r}")

            for char in data.decode("utf-8", errors="replace"):

                # Handle CRLF as a single Enter press
                if char == "\n" and previous_was_cr:
                    previous_was_cr = False
                    continue

                previous_was_cr = (char == "\r")

                # Enter key
                if char in ("\r", "\n"):
                    channel.sendall(b"\r\n")

                    command = buffer.strip()
                    buffer = ""

                    if command:
                        print(f"[COMMAND] {command}", flush=True)

                        result = shell.execute(command)

                        print(f"[RESULT] {result!r}", flush=True)

                        # Exit command
                        if result is None:
                            channel.sendall(b"logout\r\n")
                            return

                        if result:
                            output = result.replace("\n", "\r\n")
                            channel.sendall(
                                output.encode("utf-8") + b"\r\n"
                            )

                    channel.sendall(
                        shell.prompt().encode("utf-8")
                    )

                # Backspace
                elif char in ("\x7f", "\x08"):
                    if buffer:
                        buffer = buffer[:-1]
                        channel.sendall(b"\b \b")

                # Ctrl+C
                elif char == "\x03":
                    buffer = ""
                    channel.sendall(
                        b"^C\r\n" +
                        shell.prompt().encode("utf-8")
                    )

                # Normal printable characters
                elif char.isprintable():
                    if len(buffer) >= 4096:
                        continue

                    buffer += char
                    channel.sendall(char.encode("utf-8"))

        except socket.timeout:
            continue

    print("[-] Shell session ended")


def start_server():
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
        server.listen(5)

        print(
            f"[HOUDINI] SSH server listening on {HOST}:{PORT}"
        )

        while True:
            client, address = server.accept()

            print(f"[+] SSH connection from {address}")

            transport = None

            try:
                transport = paramiko.Transport(client)
                transport.add_server_key(HOST_KEY)

                ssh_handler = HoudiniSSHServer()

                transport.start_server(server=ssh_handler)

                print("[+] SSH handshake completed")

                channel = transport.accept(timeout=20)

                if channel is None:
                    print("[-] No channel established")
                    continue

                print("[+] SSH channel established")

                # Wait for interactive shell request
                deadline = time.monotonic() + 10

                while (
                    not ssh_handler.shell_requested
                    and transport.is_active()
                    and time.monotonic() < deadline
                ):
                    time.sleep(0.1)

                if not ssh_handler.shell_requested:
                    print("[-] Shell request timed out")
                    continue

                print("[+] Starting fake Ubuntu shell")

                shell = HoudiniShell(
                    username=ssh_handler.username or "root"
                )

                handle_shell(channel, shell, transport)

            except (
                paramiko.SSHException,
                OSError,
                EOFError
            ) as error:
                print(f"[-] SSH error: {error}")

            finally:
                if transport is not None:
                    transport.close()

                client.close()
                print("[-] Connection closed")


if __name__ == "__main__":
    try:
        start_server()
    except KeyboardInterrupt:
        print("\n[HOUDINI] Server stopped")
