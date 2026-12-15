import asyncio

import pytest

from src.core.storage import StorageService, StorageSettings


def _service(tmp_path, **overrides):
    settings = StorageSettings(
        _env_file=None,
        UPLOAD_DIR=tmp_path / "uploads",
        UPLOAD_ALLOWED_EXTENSIONS=".txt,.png",
        UPLOAD_MAX_SIZE_MB=1,
        **overrides,
    )
    return StorageService(settings)


def test_storage_saves_reads_and_deletes_file(tmp_path):
    service = _service(tmp_path)

    stored = asyncio.run(
        service.save(b"hello", "note.txt", content_type="text/plain")
    )

    assert stored.key.endswith(".txt")
    assert stored.filename == "note.txt"
    assert stored.size == 5
    assert stored.content_type == "text/plain"
    assert stored.url == f"/uploads/{stored.key}"
    assert (tmp_path / "uploads" / stored.key).read_bytes() == b"hello"
    assert asyncio.run(service.read(stored.key)) == b"hello"

    asyncio.run(service.delete(stored.key))

    assert not (tmp_path / "uploads" / stored.key).exists()


def test_storage_uses_generated_key_for_unsafe_filename(tmp_path):
    service = _service(tmp_path)

    stored = asyncio.run(service.save(b"data", "../../evil.txt"))

    assert stored.filename == "evil.txt"
    assert "/" not in stored.key
    assert stored.key.endswith(".txt")
    assert (tmp_path / "uploads" / stored.key).is_file()


def test_storage_rejects_disallowed_extension(tmp_path):
    service = _service(tmp_path)

    with pytest.raises(ValueError, match="not allowed"):
        asyncio.run(service.save(b"data", "script.exe"))


def test_storage_rejects_missing_extension(tmp_path):
    service = _service(tmp_path)

    with pytest.raises(ValueError, match="must include an extension"):
        asyncio.run(service.save(b"data", "README"))


def test_storage_rejects_too_large_file(tmp_path):
    service = _service(tmp_path)

    with pytest.raises(ValueError, match="maximum size"):
        asyncio.run(service.save(b"x" * (1024 * 1024 + 1), "big.txt"))


def test_storage_rejects_invalid_key(tmp_path):
    service = _service(tmp_path)

    with pytest.raises(ValueError, match="Invalid storage key"):
        asyncio.run(service.read("../secret.txt"))

    with pytest.raises(ValueError, match="Invalid storage key"):
        asyncio.run(service.delete("../secret.txt"))


def test_storage_s3_requires_bucket(tmp_path):
    service = _service(tmp_path, UPLOAD_BACKEND="s3")

    with pytest.raises(ValueError, match="S3_BUCKET"):
        asyncio.run(service.save(b"data", "file.txt"))
