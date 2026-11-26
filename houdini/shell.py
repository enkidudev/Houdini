
import shlex

from houdini.filesystem import VirtualFilesystem
from houdini.bait import seed_bait


class HoudiniShell:
    """
    Simulated Linux shell for Project Houdini.

    All commands operate on a virtual filesystem.
    No commands are executed on the Windows host.
    """

    def __init__(self, username="root"):
        self.username = username
        self.cwd = "/root"

        # Create an isolated filesystem for this SSH session.
        self.fs = VirtualFilesystem()

        # Populate the filesystem with synthetic bait.
        seed_bait(self.fs)

    def prompt(self):
        """Generate a Linux-style shell prompt."""
        if self.cwd == "/root":
            location = "~"
        elif self.cwd.startswith("/root/"):
            location = "~" + self.cwd[5:]
        else:
            location = self.cwd

        symbol = "#" if self.username == "root" else "$"

        return f"{self.username}@ubuntu-server:{location}{symbol} "

    def execute(self, command):
        """Interpret commands without invoking a real shell."""

        try:
            args = shlex.split(command)
        except ValueError:
            return "bash: syntax error: unmatched quote"

        if not args:
            return ""

        cmd = args[0]

        # ----------------------------
        # Identity commands
        # ----------------------------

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

        # ----------------------------
        # Navigation
        # ----------------------------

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
            targets = [arg for arg in args[1:] if not arg.startswith("-")]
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

            # Basic hidden-file handling.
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

        # ----------------------------
        # File reading
        # ----------------------------

        elif cmd == "cat":
            if len(args) < 2:
                return "cat: missing file operand"

            output = []

            for target in args[1:]:
                path = self.fs.resolve(target, self.cwd)

                try:
                    output.append(self.fs.read(path).rstrip("\n"))
                except FileNotFoundError:
                    output.append(
                        f"cat: {target}: No such file or directory"
                    )
                except IsADirectoryError:
                    output.append(f"cat: {target}: Is a directory")

            return "\n".join(output)

        # ----------------------------
        # Creating directories
        # ----------------------------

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

        # ----------------------------
        # Creating empty files
        # ----------------------------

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

        # ----------------------------
        # Writing virtual files
        # ----------------------------

        elif cmd == "echo":
            # Basic support for:
            # echo hello
            # echo hello > file.txt

            if ">" in args:
                index = args.index(">")

                if index + 1 >= len(args):
                    return "bash: syntax error near unexpected token"

                content = " ".join(args[1:index])
                target = args[index + 1]
                path = self.fs.resolve(target, self.cwd)

                try:
                    self.fs.write(path, content + "\n")
                    return ""
                except (FileNotFoundError, IsADirectoryError):
                    return (
                        f"bash: {target}: "
                        "No such file or directory or invalid target"
                    )

            return " ".join(args[1:])

        # ----------------------------
        # Removing virtual files
        # ----------------------------

        elif cmd == "rm":
            if len(args) < 2:
                return "rm: missing operand"

            # Deletion is deliberately not enabled until
            # VirtualFilesystem.delete() is implemented.
            return "rm: operation not supported"

        # ----------------------------
        # Session termination
        # ----------------------------

        elif cmd in ("exit", "logout"):
            return None

        # ----------------------------
        # Unknown commands
        # ----------------------------

        return f"bash: {cmd}: command not found"
