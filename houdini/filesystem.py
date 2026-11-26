
import posixpath


class VirtualFilesystem:
    def __init__(self):
        # Each path maps to a virtual file or directory.
        self.nodes = {
            "/": {"type": "dir"},
            "/root": {"type": "dir"},
            "/home": {"type": "dir"},
            "/etc": {"type": "dir"},
            "/tmp": {"type": "dir"},
            "/var": {"type": "dir"},
            "/etc/hostname": {
                "type": "file",
                "content": "ubuntu-server\n"
            }
        }

    def resolve(self, path, cwd="/root"):
        """Convert relative paths into absolute Linux paths."""
        if path == "~" or path.startswith("~/"):
            path = "/root" + path[1:]
        elif not path.startswith("/"):
            path = posixpath.join(cwd, path)

        return posixpath.normpath(path)

    def exists(self, path):
        return path in self.nodes

    def is_dir(self, path):
        return (
            self.exists(path)
            and self.nodes[path]["type"] == "dir"
        )

    def listdir(self, path):
        """List immediate children of a directory."""
        if not self.is_dir(path):
            raise NotADirectoryError(path)

        children = []

        for node_path in self.nodes:
            if node_path == path:
                continue

            if posixpath.dirname(node_path) == path:
                children.append(posixpath.basename(node_path))

        return sorted(children)

    def mkdir(self, path):
        """Create one directory."""
        if self.exists(path):
            raise FileExistsError(path)

        parent = posixpath.dirname(path)

        if not self.is_dir(parent):
            raise FileNotFoundError(parent)

        self.nodes[path] = {"type": "dir"}

    def touch(self, path):
        """Create an empty file if it does not exist."""
        if self.exists(path):
            return

        parent = posixpath.dirname(path)

        if not self.is_dir(parent):
            raise FileNotFoundError(parent)

        self.nodes[path] = {
            "type": "file",
            "content": ""
        }

    def read(self, path):
        """Read the contents of a virtual file."""
        if not self.exists(path):
            raise FileNotFoundError(path)

        if self.is_dir(path):
            raise IsADirectoryError(path)

        return self.nodes[path]["content"]

    def write(self, path, content):
        """Write text into a virtual file."""
        if not self.exists(path):
            self.touch(path)

        if self.is_dir(path):
            raise IsADirectoryError(path)

        self.nodes[path]["content"] = content
