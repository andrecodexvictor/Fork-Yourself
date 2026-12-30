"""Box dossier storage via the Sprites connector gateway.

On a Sprite, the Box connector holds the API key outside the machine and the
agent calls Box through the gateway, so no Box token ever enters the Sprite.
Set BOX_CONNECTOR_UPLOAD_URL to the gateway upload endpoint for your Box
connector. No Authorization header is sent by this code on purpose: the
gateway attaches credentials on the way out.

Without that env var, dossiers are written to a local folder that labels
itself LOCAL-ONLY in every receipt. It never pretends to be Box.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class BoxReceipt:
    filename: str
    mode: str  # "box-connector-gateway" or "local-only-fallback"
    location: str
    label: str
    readback: str = "unavailable"

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


class BoxClient:
    def __init__(self, local_dir: str | Path = "data/box_local_fallback") -> None:
        self.upload_url = os.environ.get("BOX_CONNECTOR_UPLOAD_URL", "").strip()
        self.folder_id = os.environ.get("BOX_FOLDER_ID", "").strip()
        self.local_dir = Path(local_dir)

    @property
    def mode(self) -> str:
        return "box-connector-gateway" if self.upload_url else "local-only-fallback"

    def upload_text(self, filename: str, content: str) -> BoxReceipt:
        if self.upload_url:
            try:
                return self._upload_via_gateway(filename, content)
            except Exception:
                # Honest failure: keep the dossier locally, label it clearly.
                receipt = self._save_local(filename, content)
                receipt.mode = "box-upload-failed-local-fallback"
                receipt.label = (
                    "BOX UPLOAD FAILED or unconfirmed. Copy kept LOCAL-ONLY."
                )
                return receipt
        return self._save_local(filename, content)

    def _save_local(self, filename: str, content: str) -> BoxReceipt:
        self.local_dir.mkdir(parents=True, exist_ok=True)
        path = self.local_dir / filename
        header = (
            "<!-- LOCAL-ONLY FALLBACK: "
            "No confirmed Box receipt. -->\n\n"
        )
        path.write_text(header + content, encoding="utf-8")
        return BoxReceipt(
            filename=filename,
            mode="local-only-fallback",
            location=str(path),
            label="LOCAL-ONLY (not Box): set BOX_CONNECTOR_UPLOAD_URL on the Sprite",
        )

    def _upload_via_gateway(self, filename: str, content: str) -> BoxReceipt:
        if not re.fullmatch(r"http://sprite\.internal/v1/gateway/box/[A-Za-z0-9_-]+/upload/files/content",
                            self.upload_url):
            raise ValueError("Expected the internal Sprites Box gateway")
        boundary = f"----fork-yourself-{uuid.uuid4().hex}"
        attributes = json.dumps(
            {"name": filename, "parent": {"id": self.folder_id or "0"}}
        )
        body = b"".join(
            [
                f"--{boundary}\r\n".encode(),
                b'Content-Disposition: form-data; name="attributes"\r\n\r\n',
                attributes.encode(),
                b"\r\n",
                f"--{boundary}\r\n".encode(),
                f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode(),
                b"Content-Type: text/markdown\r\n\r\n",
                content.encode("utf-8"),
                b"\r\n",
                f"--{boundary}--\r\n".encode(),
            ]
        )
        request = urllib.request.Request(
            self.upload_url,
            data=body,
            method="POST",
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        # Deliberately no Authorization header: the Sprites connector gateway
        # holds the Box key outside the Sprite and attaches it on egress.
        try:
            with urllib.request.urlopen(request, timeout=6) as response:
                payload = response.read()
        except urllib.error.HTTPError as conflict:
            if conflict.code != 409:
                raise
            item = json.loads(conflict.read())["context_info"]["conflicts"]
            if isinstance(item, list):
                item, = item
            existing = str(item["id"])
            if (item.get("type") != "file" or item.get("name") != filename
                    or not existing.isdecimal()):
                raise ValueError("Unrelated Box conflict")
            version_url = self.upload_url.removesuffix("content") + existing + "/content"
            version = urllib.request.Request(version_url, data=body, headers=request.headers)
            with urllib.request.urlopen(version, timeout=6) as response:
                payload = response.read()
            if str(json.loads(payload)["entries"][0]["id"]) != existing:
                raise ValueError("Unexpected version ID")
        entry = json.loads(payload)["entries"][0]
        file_id = str(entry["id"])
        if not file_id.isdecimal() or entry.get("name", filename) != filename:
            raise ValueError("Invalid Box file receipt")
        # Only read the file just returned by Box. Do not expose arbitrary
        # file downloads or unverified content to a visitor.
        status = "unavailable"
        root = self.upload_url.removesuffix("upload/files/content")
        expected = content.encode()
        try:
            with urllib.request.urlopen(root + f"files/{file_id}/content", timeout=5) as response:
                status = ("verified" if response.read(len(expected) + 1) == expected
                          else "mismatch")
        except (OSError, ValueError):
            pass
        return BoxReceipt(
            filename=filename,
            mode="box-connector-gateway",
            readback=status,
            location=f"box:file:{file_id}",
            label=f"Uploaded via Sprites connector · Box file id {file_id}",
        )
