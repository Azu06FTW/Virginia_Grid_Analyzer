"""Save raw files. A saved file is never changed."""

import gzip
import json
from pathlib import Path
from typing import Any, Protocol


class Store(Protocol):
    def save(self, key: str, content: bytes) -> None: ...
    def names(self, prefix: str) -> set[str]: ...


class LocalStore:
    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def save(self, key: str, content: bytes) -> None:
        path = self.folder / key
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as file:  # "x" refuses to overwrite an existing file
            file.write(content)

    def names(self, prefix: str) -> set[str]:
        files = (self.folder / prefix).rglob("*")
        return {f.relative_to(self.folder).as_posix() for f in files if f.is_file()}


def pack(record: dict[str, Any]) -> bytes:
    return gzip.compress(json.dumps(record, separators=(",", ":")).encode())


class S3Store:
    def __init__(self, client: Any, bucket: str) -> None:
        self.client = client
        self.bucket = bucket

    def save(self, key: str, content: bytes) -> None:
        # IfNoneMatch refuses to overwrite an existing file
        self.client.put_object(Bucket=self.bucket, Key=key, Body=content, IfNoneMatch="*")

    def names(self, prefix: str) -> set[str]:
        pages = self.client.get_paginator("list_objects_v2")
        found = pages.paginate(Bucket=self.bucket, Prefix=prefix)
        return {item["Key"] for page in found for item in page.get("Contents", [])}
