
import paramiko


class HoudiniSSHServer(paramiko.ServerInterface):
    """
    Handles SSH authentication, channel requests,
    and interactive shell requests for Houdini.
    """

    def __init__(self):
        self.username = None
        self.authenticated = False
        self.shell_requested = False

    # 1. Authentication methods
    def get_allowed_auths(self, username):
        return "password"

    # 2. Password authentication
    def check_auth_password(self, username, password):
        print(f"[AUTH] Login attempt: {username}")

        if username == "root" and password == "admin123":
            self.username = username
            self.authenticated = True

            print("[+] Deceptive authentication successful")
            return paramiko.AUTH_SUCCESSFUL

        print("[-] Authentication rejected")
        return paramiko.AUTH_FAILED

    # 3. SSH channel requests
    def check_channel_request(self, kind, chanid):
        print(f"[CHANNEL] Requested: {kind}")

        if kind == "session":
            print("[+] Session channel approved")
            return paramiko.OPEN_SUCCEEDED

        print(f"[-] Channel rejected: {kind}")

        return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    # 4. Pseudo-terminal requests
    def check_channel_pty_request(
        self,
        channel,
        term,
        width,
        height,
        pixelwidth,
        pixelheight,
        modes
    ):
        print(f"[PTY] Terminal requested: {term}")
        print(f"[PTY] Dimensions: {width}x{height}")

        return True

    # 5. Interactive shell requests
    def check_channel_shell_request(self, channel):
        print("[SHELL] Interactive shell requested")

        self.shell_requested = True

        return True

    # 6. Reject remote command execution
    def check_channel_exec_request(self, channel, command):
        print(f"[EXEC] Rejected command request: {command!r}")

        return False

    # 7. Reject SSH port forwarding
    def check_port_forward_request(self, address, port):
        print(f"[FORWARD] Rejected forwarding: {address}:{port}")

        return False

    # 8. Reject direct TCP forwarding
    def check_channel_direct_tcpip_request(
        self,
        chanid,
        origin,
        destination
    ):
        print(
            f"[FORWARD] Rejected TCP forwarding: "
            f"{origin} -> {destination}"
        )

        return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED
