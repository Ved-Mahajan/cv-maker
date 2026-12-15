"""QQuickImageProvider implementations for HiDPI Typst page previews and user photos/signatures."""

from __future__ import annotations

import threading

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtQuick import QQuickImageProvider

from ..paths import resolve_user_file


class PreviewImageProvider(QQuickImageProvider):
    """Serves decoded Typst PNG pages at `image://preview/<kind>/<page_idx>?rev=<n>`."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._lock = threading.Lock()
        self._pages: dict[str, list[QImage]] = {"cv": [], "cv_ats": [], "letter": []}

    def set_pages(self, kind: str, png_bytes_list: list[bytes]) -> int:
        imgs: list[QImage] = []
        for idx, data in enumerate(png_bytes_list):
            img = QImage()
            img.loadFromData(data, "PNG")
            if not img.isNull() and idx > 0:
                p = QPainter(img)
                p.fillRect(img.rect(), QColor(220, 38, 38, 28))
                p.setPen(QPen(QColor(220, 38, 38), 6))
                p.drawRect(img.rect().adjusted(3, 3, -3, -3))
                p.end()
            imgs.append(img)
        with self._lock:
            self._pages[kind] = imgs
        return len(imgs)

    def requestImage(self, id_str: str, size: QSize, requested_size: QSize) -> QImage:  # noqa: N802
        clean = id_str.split("?", 1)[0]
        parts = clean.split("/")
        kind = parts[0] if parts else "cv"
        try:
            idx = int(parts[1]) if len(parts) > 1 else 0
        except ValueError:
            idx = 0
        with self._lock:
            pages = self._pages.get(kind) or []
            img = pages[idx].copy() if 0 <= idx < len(pages) else QImage()
        if img.isNull():
            fallback = QImage(1, 1, QImage.Format.Format_ARGB32)
            fallback.fill(Qt.GlobalColor.transparent)
            return fallback
        if requested_size.isValid() and requested_size.width() > 0 and requested_size.height() > 0:
            return img.scaled(requested_size, Qt.AspectRatioMode.KeepAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
        return img


class UserImageProvider(QQuickImageProvider):
    """Serves user profile photo/signature at `image://userfile/<stem>?rev=<n>`."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._lock = threading.Lock()
        self._paths: dict[str, str] = {}

    def set_path(self, stem: str, raw_path: str) -> None:
        with self._lock:
            self._paths[stem] = raw_path or ""

    def requestImage(self, id_str: str, size: QSize, requested_size: QSize) -> QImage:  # noqa: N802
        stem = id_str.split("?", 1)[0].strip("/")
        with self._lock:
            raw = self._paths.get(stem, "")
        resolved = resolve_user_file(raw) if raw else None
        if resolved and resolved.is_file():
            img = QImage(str(resolved))
            if not img.isNull():
                if requested_size.isValid() and requested_size.width() > 0:
                    return img.scaled(requested_size, Qt.AspectRatioMode.KeepAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation)
                return img
        fallback = QImage(1, 1, QImage.Format.Format_ARGB32)
        fallback.fill(Qt.GlobalColor.transparent)
        return fallback
