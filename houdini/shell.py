
import shlex
from datetime import datetime, timezone

from houdini.filesystem import VirtualFilesystem
from houdini.bait import seed_bait


class HoudiniShell:
    """
    Simulated Linux shell for Project Houdini.

    All filesystem operations are virtual.
    No commands execute on the Windows host.
    """

    def __init__(self, username="root"):
        self.username = username
        self.cwd = "/root"
        self.command_history = []

        # Each SSH session receives an isolated filesystem.
        self.fs = VirtualFilesystem()
        seed_bait(self.fs)

    # ----------------------------------------
    # Shell prompt
    # ----------------------------------------

    def prompt(self):
        if self.cwd == "/root":
            location = "~"
        elif self.cwd.startswith("/root/"):
            location = "~" + self.cwd[5:]
        else:
            location = self.cwd

        symbol = "#" if self.username == "root" else "$"

        return f"{self.username}@ubuntu-server:{location}{symbol} "

    # ----------------------------------------
    # Command interpreter
    # ----------------------------------------

    def execute(self, command):
        try:
            args = shlex.split(command)
        except ValueError:
            return "bash: syntax error: unmatched quote"

        if not args:
            return ""

        cmd = args[0]

        # Record commands in the session's simulated history.
        self.command_history.append(command)

        # ----------------------------------------
        # Identity and system information
        # ----------------------------------------

        if cmd == "whoami":
            return self.username

        elif cmd == "id":
            if self.username == "root":
                return "uid=0(root) gid=0(root) groups=0(root)"

            return (
                f"uid=1000({self.username}) "
                f"gid=1000({self.username}) "
                f"groups=1000({self.username})"
            )

        elif cmd == "hostname":
            return "ubuntu-server"

        elif cmd == "uname":
            if "-a" in args:
                return (
                    "Linux ubuntu-server 5.15.0-91-generic "
                    "#101-Ubuntu SMP x86_64 GNU/Linux"
                )
            return "Linux"

        elif cmd == "date":
            return datetime.now(
                timezone.utc
            ).strftime("%a %b %d %H:%M:%S UTC %Y")

        elif cmd == "uptime":
            return (
                "14:22:08 up 17 days, 4:32, "
                "2 users, load average: 0.08, 0.12, 0.06"
            )

        # ----------------------------------------
        # Navigation
        # ----------------------------------------

        elif cmd == "pwd":
            return self.cwd

        elif cmd == "cd":
            target = args[1] if len(args) > 1 else "/root"
            path = self.fs.resolve(target, self.cwd)

            if self.fs.is_dir(path):
                self.cwd = path
                return ""

            if self.fs.exists(path):
                return f"bash: cd: {target}: Not a directory"

            return f"bash: cd: {target}: No such file or directory"

        elif cmd == "ls":
            targets = [
                arg for arg in args[1:]
                if not arg.startswith("-")
            ]

            target = targets[0] if targets else self.cwd
            path = self.fs.resolve(target, self.cwd)

            if not self.fs.exists(path):
                return (
                    f"ls: cannot access '{target}': "
                    "No such file or directory"
                )

            if not self.fs.is_dir(path):
                return target

            files = self.fs.listdir(path)

            show_hidden = any(
                arg.startswith("-") and "a" in arg[1:]
                for arg in args[1:]
            )

            if not show_hidden:
                files = [
                    name for name in files
                    if not name.startswith(".")
                ]

            return "  ".join(files)

        # ----------------------------------------
        # Reading virtual files
        # ----------------------------------------

        elif cmd == "cat":
            if len(args) < 2:
                return "cat: missing file operand"

            output = []

            for target in args[1:]:
                path = self.fs.resolve(target, self.cwd)

                try:
                    output.append(
                        self.fs.read(path).rstrip("\n")
                    )
                except FileNotFoundError:
                    output.append(
                        f"cat: {target}: No such file or directory"
                    )
                except IsADirectoryError:
                    output.append(
                        f"cat: {target}: Is a directory"
                    )

            return "\n".join(output)

        elif cmd == "grep":
            if len(args) < 3:
                return "Usage: grep PATTERN FILE"

            pattern = args[1]
            target = args[2]
            path = self.fs.resolve(target, self.cwd)

            try:
                content = self.fs.read(path)
            except FileNotFoundError:
                return f"grep: {target}: No such file or directory"
            except IsADirectoryError:
                return f"grep: {target}: Is a directory"

            return "\n".join(
                line for line in content.splitlines()
                if pattern in line
            )

        elif cmd == "find":
            target = args[1] if len(args) > 1 else "."
            path = self.fs.resolve(target, self.cwd)

            if not self.fs.exists(path):
                return (
                    f"find: '{target}': "
                    "No such file or directory"
                )

            prefix = path.rstrip("/") + "/"

            matches = [
                node_path
                for node_path in self.fs.nodes
                if node_path == path
                or node_path.startswith(prefix)
            ]

            return "\n".join(sorted(matches)[:100])

        # ----------------------------------------
        # Creating directories
        # ----------------------------------------

        elif cmd == "mkdir":
            if len(args) < 2:
                return "mkdir: missing operand"

            errors = []

            for target in args[1:]:
                path = self.fs.resolve(target, self.cwd)

                try:
                    self.fs.mkdir(path)
                except FileExistsError:
                    errors.append(
                        f"mkdir: cannot create directory "
                        f"'{target}': File exists"
                    )
                except FileNotFoundError:
                    errors.append(
                        f"mkdir: cannot create directory "
                        f"'{target}': No such file or directory"
                    )

            return "\n".join(errors)

        # ----------------------------------------
        # Creating files
        # ----------------------------------------

        elif cmd == "touch":
            if len(args) < 2:
                return "touch: missing file operand"

            errors = []

            for target in args[1:]:
                path = self.fs.resolve(target, self.cwd)

                try:
                    self.fs.touch(path)
                except FileNotFoundError:
                    errors.append(
                        f"touch: cannot touch '{target}': "
                        "No such file or directory"
                    )

            return "\n".join(errors)

        # ----------------------------------------
        # Writing virtual files
        # ----------------------------------------

        elif cmd == "echo":
            if ">" in args:
                index = args.index(">")

                if index + 1 >= len(args):
                    return (
                        "bash: syntax error near "
                        "unexpected token"
                    )

                content = " ".join(args[1:index])
                target = args[index + 1]
                path = self.fs.resolve(target, self.cwd)

                try:
                    self.fs.write(path, content + "\n")
                    return ""
                except FileNotFoundError:
                    return (
                        f"bash: {target}: "
                        "No such file or directory"
                    )
                except IsADirectoryError:
                    return f"bash: {target}: Is a directory"

            return " ".join(args[1:])

        # ----------------------------------------
        # Virtual file deletion
        # ----------------------------------------

        elif cmd == "rm":
            if len(args) < 2:
                return "rm: missing operand"

            return "rm: operation not supported"

        # ----------------------------------------
        # Process and memory enumeration
        # ----------------------------------------

        elif cmd == "ps":
            return (
                "USER       PID  %CPU %MEM COMMAND\n"
                "root         1   0.0  0.1 /sbin/init\n"
                "root       722   0.0  0.2 /usr/sbin/sshd -D\n"
                "postgres   934   0.2  1.4 postgres\n"
                "root      1520   0.0  0.1 -bash\n"
                "root      1582   0.0  0.1 ps aux"
            )

        elif cmd == "free":
            return (
                "               total     used     free\n"
                "Mem:         4048000  1390000  2658000\n"
                "Swap:        1048000        0  1048000"
            )

        elif cmd == "df":
            return (
                "Filesystem     1K-blocks    Used Available Use% Mounted on\n"
                "/dev/sda1       20480000 6240000  14240000  31% /\n"
                "tmpfs            2024000       0   2024000   0% /dev/shm"
            )

        # ----------------------------------------
        # Fake network enumeration
        # ----------------------------------------

        elif cmd == "ip":
            if len(args) > 1 and args[1] in (
                "a", "addr", "address"
            ):
                return (
                    "1: lo: <LOOPBACK,UP,LOWER_UP>\n"
                    "    inet 127.0.0.1/8 scope host lo\n"
                    "2: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP>\n"
                    "    inet 192.0.2.10/24 scope global eth0"
                )

            return "Usage: ip address"

        elif cmd in ("netstat", "ss"):
            return (
                "Netid  State   Local Address:Port\n"
                "tcp    LISTEN  0.0.0.0:22\n"
                "tcp    LISTEN  127.0.0.1:5432\n"
                "tcp    LISTEN  127.0.0.1:6379"
            )

        # ----------------------------------------
        # Fake system services
        # ----------------------------------------

        elif cmd == "systemctl":
            if len(args) >= 3 and args[1] == "status":
                service = args[2].removesuffix(".service")

                if service in (
                    "ssh", "sshd", "postgresql", "redis"
                ):
                    return (
                        f"● {service}.service - {service} service\n"
                        "     Loaded: loaded\n"
                        "     Active: active (running)"
                    )

                return (
                    f"Unit {service}.service "
                    "could not be found."
                )

            return "Unsupported systemctl operation"

        # ----------------------------------------
        # History and terminal utilities
        # ----------------------------------------

        elif cmd == "history":
            return "\n".join(
                f"{i}  {entry}"
                for i, entry in enumerate(
                    self.command_history, start=1
                )
            )

        elif cmd == "clear":
            return "\x1b[2J\x1b[H"

        # ----------------------------------------
        # Session termination
        # ----------------------------------------

        elif cmd in ("exit", "logout"):
            return None

        # ----------------------------------------
        # Unknown commands
        # ----------------------------------------

        return f"bash: {cmd}: command not found"
