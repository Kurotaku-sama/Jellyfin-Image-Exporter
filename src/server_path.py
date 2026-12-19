import sys
sys.dont_write_bytecode = True
import os
import re

# Characters Windows does not allow in file or folder names
WINDOWS_INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

class ServerPath:
    """
    Helpers for paths reported by the Jellyfin server.

    These paths describe the server's file system, which can run a
    different OS than the machine this tool runs on (e.g. Jellyfin on
    Windows and the exporter on Linux, or the other way around). They are
    therefore handled as plain strings and never passed to os.path, which
    would only understand the local OS's path style.
    """

    @staticmethod
    def is_windows_path(path):
        """Checks whether a server path uses Windows style, i.e. a drive letter ("D:\\...") or UNC share ("\\\\server\\...")."""
        return bool(re.match(r"^[A-Za-z]:[\\/]", path)) or path.startswith("\\\\")

    @staticmethod
    def split(path):
        """
        Splits a server path into its components.

        Windows paths are split on both separators, POSIX paths only on
        "/", since a backslash is a valid character in a Linux file name.

        Args:
            path (str): Path as reported by the server

        Returns:
            list: Non-empty path components, e.g. ["mnt", "media", "Show"]
        """
        if not path:
            return []
        separators = r"[\\/]" if ServerPath.is_windows_path(path) else r"/"
        return [part for part in re.split(separators, path) if part]

    @staticmethod
    def basename(path):
        """Returns the last component of a server path, trailing separators ignored."""
        parts = ServerPath.split(path)
        return parts[-1] if parts else ""

    @staticmethod
    def relative_parts(path, root):
        """
        Returns the components of a server path below the given root.

        Windows paths are compared case-insensitively, since the Windows
        file system treats "D:\\Media" and "d:\\media" as the same folder.

        Args:
            path (str): Server path of an item
            root (str): Server path of a library root or parent folder

        Returns:
            list|None: Components below root (empty if path equals root),
            or None if path does not lie inside root
        """
        path_parts = ServerPath.split(path)
        root_parts = ServerPath.split(root)
        if not root_parts or len(path_parts) < len(root_parts):
            return None

        # Compare only the leading part of the item path with the root
        if ServerPath.is_windows_path(root):
            matches = [part.lower() for part in path_parts[:len(root_parts)]] == [part.lower() for part in root_parts]
        else:
            matches = path_parts[:len(root_parts)] == root_parts
        return path_parts[len(root_parts):] if matches else None

    @staticmethod
    def sanitize_component(name):
        """
        Makes a single path component usable on the local file system.

        On Windows, characters it doesn't allow (e.g. ":" in a folder
        name coming from a Linux server) are removed, as well as trailing
        dots and spaces. Other systems only forbid "/", which can't occur
        inside a single component, so the name stays untouched there and
        keeps matching the original media file name exactly.

        Args:
            name (str): A single file or folder name

        Returns:
            str: The name, safe to use on the local OS
        """
        if os.name != "nt":
            return name
        return WINDOWS_INVALID_CHARS.sub("", name).rstrip(". ") or "_"

    @staticmethod
    def to_local(base, parts):
        """
        Joins server path components onto a local base path using the
        local OS's separators, sanitizing every component on the way.

        Args:
            base (str): Local base path, e.g. an export target path
            parts (list): Server path components

        Returns:
            str: The local path
        """
        return os.path.join(base, *[ServerPath.sanitize_component(part) for part in parts])