
import posixpath
import shlex


class HoudiniShell:
    def __init__(self, username="root"):
        self.username = username
        self.cwd = "/root"

        # Simulated Linux directories
        self.filesystem = {
            "/": ["root", "home", "etc", "var", "tmp"],
            "/root": [".bashrc", ".ssh", "notes.txt"],
            "/root/.ssh": ["authorized_keys"],
            "/home": ["admin", "deploy"],
            "/home/admin": ["documents"],
            "/home/deploy": [],
            "/etc": ["passwd", "hostname", "ssh"],
            "/etc/ssh": ["sshd_config"],
            "/var": ["log", "www"],
            "/var/log": ["auth.log", "syslog"],
            "/var/www": ["html"],
            "/tmp": [],
        }

    def prompt(self):
        location = "~" if self.cwd == "/root" else self.cwd
        return f"{self.username}@ubuntu-server:{location}# "

    def resolve(self, path):
        if path.startswith("~"):
            path = "/root" + path[1:]
        elif not path.startswith("/"):
            path = posixpath.join(self.cwd, path)

        return posixpath.normpath(path)

    def execute(self, command):
        try:
            args = shlex.split(command)
        except ValueError:
            return "bash: syntax error: unmatched quote"

        if not args:
            return ""

        cmd = args[0]

        if cmd == "whoami":
            return self.username

        elif cmd == "id":
            return (
                "uid=0(root) gid=0(root) "
                "groups=0(root)"
            )

        elif cmd == "pwd":
            return self.cwd

        elif cmd == "ls":
            path = self.resolve(args[1]) if len(args) > 1 else self.cwd

            if path in self.filesystem:
                return "  ".join(self.filesystem[path])

            return f"ls: cannot access '{path}': No such file or directory"

        elif cmd == "cd":
            target = args[1] if len(args) > 1 else "/root"
            path = self.resolve(target)

            if path in self.filesystem:
                self.cwd = path
                return ""

            return f"bash: cd: {target}: No such file or directory"

        elif cmd == "exit":
            return None

        return f"bash: {cmd}: command not found"
