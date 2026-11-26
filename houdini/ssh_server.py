
import paramiko


class HoudiniSSHServer(paramiko.ServerInterface):

    def __init__(self, telemetry, session_id):
        self.telemetry = telemetry
        self.session_id = session_id

        self.username = None
        self.shell_requested = False
        self.auth_attempts = 0

    def get_allowed_auths(self, username):
        return "password"

    def check_auth_password(self, username, password):
        self.auth_attempts += 1

        # Fixed development-only deception credentials.
        accepted = (
            username == "root"
            and password == "admin123"
        )

        self.telemetry.record(
            self.session_id,
            "authentication",
            username=username,
            attempt=self.auth_attempts,
            method="password",
            accepted=accepted,
            password_length=len(password)
        )

        # Never log submitted plaintext passwords.
        if accepted:
            self.username = username
            return paramiko.AUTH_SUCCESSFUL

        return paramiko.AUTH_FAILED

    def check_channel_request(self, kind, chanid):
        allowed = kind == "session"

        self.telemetry.record(
            self.session_id,
            "channel_request",
            channel_type=kind,
            accepted=allowed
        )

        if allowed:
            return paramiko.OPEN_SUCCEEDED

        return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def check_channel_pty_request(
        self, channel, term, width, height,
        pixelwidth, pixelheight, modes
    ):
        self.telemetry.record(
            self.session_id,
            "pty_request",
            terminal=term.decode(
                "utf-8", errors="replace"
            ) if isinstance(term, bytes) else str(term),
            width=width,
            height=height
        )

        return True

    def check_channel_shell_request(self, channel):
        self.shell_requested = True

        self.telemetry.record(
            self.session_id,
            "shell_requested"
        )

        return True

    def check_channel_exec_request(self, channel, command):
        self.telemetry.record(
            self.session_id,
            "exec_rejected",
            command=command.decode(
                "utf-8", errors="replace"
            )[:4096] if isinstance(command, bytes)
            else str(command)[:4096]
        )
        return False

    def check_port_forward_request(self, address, port):
        return False

    def check_channel_direct_tcpip_request(
        self, chanid, origin, destination
    ):
        return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED
