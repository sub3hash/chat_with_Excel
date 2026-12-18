"""The two directories that hold the original Excel files: mother_matrix/ and av/."""
import threading
from functools import lru_cache

from . import config

DIRECTORIES = ("mother_matrix", "av")
EXTENSIONS = (".xlsx", ".xlsm")


def is_workbook(name):
    return name.lower().endswith(EXTENSIONS) and not name.startswith("~$")


class LocalStorage:
    def __init__(self, root):
        self.root = root
        for directory in DIRECTORIES:
            (root / directory).mkdir(parents=True, exist_ok=True)

    def list(self, directory):
        """Returns {file name: version}. The version changes whenever the file does."""
        found = {}
        for path in sorted((self.root / directory).iterdir()):
            if path.is_file() and is_workbook(path.name):
                stat = path.stat()
                found[path.name] = f"{stat.st_mtime_ns}-{stat.st_size}"
        return found

    def read(self, directory, name):
        return (self.root / directory / name).read_bytes()

    def write(self, directory, name, content):
        (self.root / directory / name).write_bytes(content)


class CloudStorage:
    def __init__(self, project, bucket):
        from google.cloud import storage
        self.bucket = storage.Client(project=project).bucket(bucket)

    def list(self, directory):
        prefix = f"{directory}/"
        blobs = self.bucket.client.list_blobs(self.bucket, prefix=prefix, delimiter="/")
        return {b.name.removeprefix(prefix): str(b.generation) for b in blobs
                if is_workbook(b.name.removeprefix(prefix))}

    def read(self, directory, name):
        return self.bucket.blob(f"{directory}/{name}").download_as_bytes()

    def write(self, directory, name, content):
        self.bucket.blob(f"{directory}/{name}").upload_from_string(
            content, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


_lock = threading.Lock()


@lru_cache
def _create():
    if config.BACKEND == "gcp":
        return CloudStorage(config.PROJECT, config.BUCKET)
    return LocalStorage(config.LOCAL_DATA_DIR)


def get_storage():
    with _lock:
        return _create()
