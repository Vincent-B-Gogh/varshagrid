from dataclasses import dataclass
from io import BytesIO, SEEK_CUR, SEEK_END, SEEK_SET
import os
from pathlib import Path
import tempfile
from typing import BinaryIO
from uuid import uuid4

from fastapi import UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError

from .config import (
    ALLOWED_IMAGE_MIME_EXT,
    MAX_IMAGE_DIMENSION,
    MAX_IMAGE_PIXELS,
    MAX_SANITISED_OUTPUT_BYTES,
    MAX_UPLOAD_BYTES,
    PILLOW_FORMAT_META,
    SUPPORTED_PILLOW_FORMATS,
    UPLOAD_READ_CHUNK_BYTES,
)

_CONVERTIBLE_MODES: frozenset[str] = frozenset(
    {"1", "L", "LA", "P", "PA", "RGB", "RGBA", "RGBX", "RGBa", "CMYK", "YCbCr"}
)


class ImageValidationError(Exception):
    """Raised when an uploaded image fails validation, limits, or decoding."""

    def __init__(self, detail: str, status_code: int = status.HTTP_400_BAD_REQUEST) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


@dataclass(frozen=True)
class SanitisedImage:
    """In-memory sanitised image ready for safe persistence."""

    data: bytes
    format: str
    mime_type: str
    extension: str
    width: int
    height: int


class _BoundedBytesWriter:
    """Seekable in-memory binary sink that aborts as soon as output exceeds max_bytes."""

    def __init__(self, max_bytes: int) -> None:
        self.max_bytes = max_bytes
        self._buf = BytesIO()
        self._size = 0

    def _limit_error(self) -> ImageValidationError:
        limit_mb = self.max_bytes / (1024 * 1024)
        label = f"{int(limit_mb)}" if limit_mb.is_integer() else f"{limit_mb:.2f}"
        return ImageValidationError(
            f"Sanitised image exceeds the {label} MB output size limit.",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        )

    def write(self, data: bytes | bytearray | memoryview) -> int:
        view = memoryview(data)
        end_pos = self._buf.tell() + len(view)
        if end_pos > self.max_bytes:
            raise self._limit_error()
        written = self._buf.write(view)
        if end_pos > self._size:
            self._size = end_pos
        return written

    def seek(self, offset: int, whence: int = SEEK_SET) -> int:
        if whence == SEEK_SET:
            target = offset
        elif whence == SEEK_CUR:
            target = self._buf.tell() + offset
        elif whence == SEEK_END:
            target = self._size + offset
        else:
            raise ValueError(f"Unsupported whence value: {whence}")

        if target < 0:
            raise ValueError("Negative seek position.")
        if target > self.max_bytes:
            raise self._limit_error()
        return self._buf.seek(target, SEEK_SET)

    def tell(self) -> int:
        return self._buf.tell()

    def flush(self) -> None:
        self._buf.flush()

    def getvalue(self) -> bytes:
        return self._buf.getvalue()

    def close(self) -> None:
        self._buf.close()


def normalize_declared_mime(content_type: str | None) -> str:
    """Strip MIME parameters (e.g. '; charset=...') and lowercase."""
    if not content_type:
        return ""
    return content_type.split(";", 1)[0].strip().lower()


def read_bounded_upload(
    upload: UploadFile | BinaryIO,
    *,
    max_bytes: int = MAX_UPLOAD_BYTES,
    chunk_size: int = UPLOAD_READ_CHUNK_BYTES,
) -> bytes:
    """Synchronously read an uploaded stream in bounded chunks, rejecting > max_bytes early."""
    stream = upload.file if hasattr(upload, "file") else upload
    chunks: list[bytes] = []
    total = 0
    while True:
        remaining_budget = (max_bytes + 1) - total
        to_read = min(chunk_size, remaining_budget)
        chunk = stream.read(to_read)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            limit_mb = max_bytes / (1024 * 1024)
            label = f"{int(limit_mb)}" if limit_mb.is_integer() else f"{limit_mb:.2f}"
            raise ImageValidationError(
                f"Uploaded image exceeds the {label} MB size limit.",
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            )
        chunks.append(chunk)

    raw_bytes = b"".join(chunks)
    if len(raw_bytes) == 0:
        raise ImageValidationError(
            "Uploaded image file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return raw_bytes


def _check_dimensions(
    width: int,
    height: int,
    *,
    max_dimension: int,
    max_pixels: int,
) -> None:
    if width <= 0 or height <= 0:
        raise ImageValidationError("Image dimensions must be positive.")
    if width > max_dimension or height > max_dimension:
        raise ImageValidationError(
            f"Image dimensions ({width}x{height}) exceed the {max_dimension} px limit."
        )
    if width * height > max_pixels:
        raise ImageValidationError(
            f"Image resolution ({width * height:,} pixels) exceeds the {max_pixels:,}-pixel limit."
        )


def _check_not_animated(img: Image.Image) -> None:
    if getattr(img, "is_animated", False) or getattr(img, "n_frames", 1) > 1:
        raise ImageValidationError(
            "Animated images (APNG / animated WebP) are not supported. Upload a single static frame."
        )


def _has_transparency_info(img: Image.Image) -> bool:
    return img.info.get("transparency") is not None


def _normalize_mode_for_output(img: Image.Image, target_format: str) -> Image.Image:
    """Normalize color mode and materialize tRNS/palette transparency into alpha channels.

    Must run before source metadata (``.info``) is cleared so PNG ``tRNS`` keys on
    ``RGB``, ``L``, ``1``, and ``P`` images are baked into real alpha pixels.
    """
    mode = img.mode
    if mode not in _CONVERTIBLE_MODES:
        raise ImageValidationError(f"Unsupported image color mode: {mode}.")

    has_tRNS = _has_transparency_info(img)

    if target_format == "JPEG":
        has_alpha = mode in ("RGBA", "LA", "RGBa", "PA") or (
            mode in ("P", "RGB", "L", "1") and has_tRNS
        )
        if has_alpha:
            rgba = img.convert("RGBA")
            alpha: Image.Image | None = None
            try:
                alpha = rgba.getchannel("A")
                background = Image.new("RGB", rgba.size, (255, 255, 255))
                background.paste(rgba, mask=alpha)
                return background
            finally:
                if alpha is not None:
                    alpha.close()
                if rgba is not img:
                    rgba.close()
        if mode in ("L", "RGB"):
            return img
        return img.convert("RGB")

    # PNG or WEBP target: expand palettes and materialize tRNS transparency into alpha
    if mode in ("PA", "RGBa") or (mode == "P" and has_tRNS):
        return img.convert("RGBA")
    if mode == "P":
        return img.convert("RGB")
    if mode == "RGB":
        return img.convert("RGBA") if has_tRNS else img
    if mode in ("L", "1"):
        if has_tRNS:
            return img.convert("LA") if target_format == "PNG" else img.convert("RGBA")
        return img if mode == "L" else img.convert("L")
    if mode == "LA":
        return img if target_format == "PNG" else img.convert("RGBA")
    if mode in ("CMYK", "YCbCr", "RGBX"):
        return img.convert("RGB")
    return img


def _strip_image_metadata(img: Image.Image) -> None:
    """Scrub all metadata dictionaries and cached EXIF/text state before encoding."""
    img.info.clear()
    if hasattr(img, "_exif"):
        img._exif = None
    if hasattr(img, "text") and isinstance(img.text, dict):
        img.text.clear()
    if hasattr(img, "applist") and isinstance(img.applist, list):
        img.applist.clear()
    if hasattr(img, "encoderinfo"):
        img.encoderinfo = {}


def _reencode_clean_image(
    img: Image.Image,
    target_format: str,
    *,
    max_output_bytes: int = MAX_SANITISED_OUTPUT_BYTES,
) -> tuple[bytes, int, int]:
    """Scrub metadata in-place and re-encode directly into a size-bounded buffer."""
    _strip_image_metadata(img)
    out = _BoundedBytesWriter(max_output_bytes)
    try:
        if target_format == "JPEG":
            img.save(out, format="JPEG", quality=90, optimize=True)
        elif target_format == "PNG":
            img.save(out, format="PNG", optimize=True)
        elif target_format == "WEBP":
            img.save(out, format="WEBP", quality=90)
        else:
            raise ImageValidationError("Unsupported image format.")
        encoded = out.getvalue()
        if len(encoded) > max_output_bytes:
            raise out._limit_error()
        return encoded, img.width, img.height
    finally:
        out.close()


def validate_and_sanitise_image(
    raw_bytes: bytes,
    declared_mime: str | None = None,
    *,
    max_pixels: int = MAX_IMAGE_PIXELS,
    max_dimension: int = MAX_IMAGE_DIMENSION,
    max_output_bytes: int = MAX_SANITISED_OUTPUT_BYTES,
) -> SanitisedImage:
    """Validate, strip metadata, apply EXIF orientation, and safely re-encode an image.

    Processing lifecycle (keeps at most one active full-resolution pixel buffer in memory):
    1. Pass 1 (Header inspection): ``Image.open()`` parses headers only; format, MIME,
       static-frame, and dimension/pixel bounds are checked before ``verify()`` so
       oversized headers are rejected prior to full pixel decoding without altering
       process-global ``warnings`` filters or ``Image.MAX_IMAGE_PIXELS``.
    2. Pass 2 (Decode & in-place orientation): Reopen after ``verify()``, re-check
       bounds before ``load()``, then apply ``ImageOps.exif_transpose(..., in_place=True)``
       so orientation is baked without retaining a duplicate image copy.
    3. Mode normalisation: Materialize ``tRNS``/palette transparency into alpha channels
       while ``.info`` is still intact; immediately close the prior image if replaced.
    4. Scrub & bounded encode: Clear metadata on the single remaining image and encode
       into ``_BoundedBytesWriter(max_output_bytes)`` without intermediate ``tobytes()``
       copies, closing the image immediately afterward.
    """
    if not raw_bytes:
        raise ImageValidationError("Uploaded image file is empty.")

    normalized_mime = normalize_declared_mime(declared_mime)
    if declared_mime is not None and normalized_mime not in ALLOWED_IMAGE_MIME_EXT:
        raise ImageValidationError(
            "Unsupported image format. Allowed types: JPEG, PNG, WebP."
        )

    current_img: Image.Image | None = None
    try:
        # Pass 1: header inspect + dimension guard before verify()/pixel decode
        with Image.open(BytesIO(raw_bytes), formats=SUPPORTED_PILLOW_FORMATS) as verified_img:
            detected_format = (verified_img.format or "").upper()
            if detected_format not in PILLOW_FORMAT_META:
                raise ImageValidationError(
                    "Unsupported image format. Allowed types: JPEG, PNG, WebP."
                )

            expected_mime, expected_ext = PILLOW_FORMAT_META[detected_format]
            if normalized_mime and normalized_mime != expected_mime:
                raise ImageValidationError(
                    "Uploaded image contents do not match the declared image format."
                )

            _check_not_animated(verified_img)
            _check_dimensions(
                verified_img.width,
                verified_img.height,
                max_dimension=max_dimension,
                max_pixels=max_pixels,
            )
            verified_img.verify()

        # Pass 2: reopen after verify(), enforce bounds before load(), then process sequentially
        current_img = Image.open(BytesIO(raw_bytes), formats=SUPPORTED_PILLOW_FORMATS)
        recheck_format = (current_img.format or "").upper()
        if recheck_format != detected_format:
            raise ImageValidationError("Image format could not be verified consistently.")

        _check_not_animated(current_img)
        _check_dimensions(
            current_img.width,
            current_img.height,
            max_dimension=max_dimension,
            max_pixels=max_pixels,
        )
        current_img.load()

        ImageOps.exif_transpose(current_img, in_place=True)
        _check_dimensions(
            current_img.width,
            current_img.height,
            max_dimension=max_dimension,
            max_pixels=max_pixels,
        )

        normalized_img = _normalize_mode_for_output(current_img, detected_format)
        if normalized_img is not current_img:
            current_img.close()
            current_img = normalized_img

        sanitised_bytes, out_w, out_h = _reencode_clean_image(
            current_img,
            detected_format,
            max_output_bytes=max_output_bytes,
        )

    except ImageValidationError:
        raise
    except Image.DecompressionBombError as exc:
        raise ImageValidationError(
            "Image exceeds safe pixel decompression limits."
        ) from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, EOFError) as exc:
        raise ImageValidationError(
            "Uploaded file is not a valid, complete JPEG, PNG, or WebP image."
        ) from exc
    finally:
        if current_img is not None:
            current_img.close()

    return SanitisedImage(
        data=sanitised_bytes,
        format=detected_format,
        mime_type=expected_mime,
        extension=expected_ext,
        width=out_w,
        height=out_h,
    )


def save_sanitised_attachment(
    upload_dir: Path,
    sanitised: SanitisedImage,
    *,
    max_output_bytes: int = MAX_SANITISED_OUTPUT_BYTES,
) -> tuple[str, Path]:
    """Persist sanitised image bytes into upload_dir without overwriting existing files.

    Primary path writes & fsyncs a temp file and publishes it atomically via ``os.link``.
    If the underlying filesystem rejects hard links, falls back to OS-level exclusive
    creation (``open(..., "xb")`` / ``O_CREAT | O_EXCL``) with partial-write cleanup.
    Limitation: Python's standard library provides no portable ``RENAME_NOREPLACE`` across
    POSIX and Windows, so the non-hardlink fallback relies on exclusive creation rather than
    atomic rename-without-overwrite; ``attachment_ref`` is only persisted/returned after
    ``fsync`` completes.
    """
    if len(sanitised.data) > max_output_bytes:
        limit_mb = max_output_bytes / (1024 * 1024)
        label = f"{int(limit_mb)}" if limit_mb.is_integer() else f"{limit_mb:.2f}"
        raise ImageValidationError(
            f"Sanitised image exceeds the {label} MB output size limit.",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        )

    upload_dir.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=upload_dir,
            prefix=".tmp_civiceye_",
            suffix=sanitised.extension,
            delete=False,
        ) as tmp_file:
            tmp_path = Path(tmp_file.name)
            tmp_file.write(sanitised.data)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())

        use_exclusive_fallback = False
        for _ in range(5):
            attachment_ref = f"{uuid4().hex}{sanitised.extension}"
            target_path = upload_dir / attachment_ref

            if not use_exclusive_fallback:
                try:
                    os.link(tmp_path, target_path)
                    return attachment_ref, target_path
                except FileExistsError:
                    continue
                except OSError:
                    # Filesystem does not support hard links; switch to O_CREAT|O_EXCL fallback
                    use_exclusive_fallback = True

            try:
                out_file = open(target_path, "xb")
            except FileExistsError:
                continue
            try:
                with out_file:
                    out_file.write(sanitised.data)
                    out_file.flush()
                    os.fsync(out_file.fileno())
            except BaseException:
                target_path.unlink(missing_ok=True)
                raise
            return attachment_ref, target_path

        raise OSError("Unable to allocate a unique attachment filename.")
    finally:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
