import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from pydantic_settings import BaseSettings, SettingsConfigDict


class StorageSettings(BaseSettings):
    UPLOAD_BACKEND: Literal["local", "s3"] = "local"
    UPLOAD_DIR: Path = Path("./uploads")
    UPLOAD_BASE_URL: str = "/uploads"
    UPLOAD_MAX_SIZE_MB: int = 10
    UPLOAD_ALLOWED_EXTENSIONS: str = ".png,.jpg,.jpeg,.gif,.webp,.pdf"

    S3_BUCKET: str = ""
    S3_REGION: str = "us-east-1"
    S3_ENDPOINT_URL: str = ""
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""
    S3_PUBLIC_URL: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


@dataclass(frozen=True)
class StoredFile:
    key: str
    url: str
    filename: str
    size: int
    content_type: str | None = None


class StorageService:

    def __init__(self, settings: StorageSettings | None = None):
        self.settings = settings or StorageSettings()
        self._s3: Any = None

    def _allowed_extensions(self) -> set[str]:
        extensions: set[str] = set()

        for raw in self.settings.UPLOAD_ALLOWED_EXTENSIONS.split(","):
            extension = raw.strip().lower()
            if not extension:
                continue
            if not extension.startswith("."):
                extension = f".{extension}"
            extensions.add(extension)

        return extensions

    def _validate(self, filename: str, data: bytes) -> tuple[str, str]:
        safe_name = Path(filename.replace("\\", "/")).name.strip()
        suffix = Path(safe_name).suffix.lower()

        if not safe_name or not suffix:
            raise ValueError("Filename must include an extension")

        allowed = self._allowed_extensions()
        if allowed and suffix not in allowed:
            accepted = ", ".join(sorted(allowed))
            raise ValueError(
                f"File extension {suffix} is not allowed ({accepted})"
            )

        max_mb = self.settings.UPLOAD_MAX_SIZE_MB
        if max_mb > 0 and len(data) > max_mb * 1024 * 1024:
            raise ValueError(
                f"File exceeds the maximum size of {max_mb} MB"
            )

        return safe_name, suffix

    def _local_path(self, key: str) -> Path:
        base = self.settings.UPLOAD_DIR.resolve()
        path = (base / key).resolve()

        if path == base or not path.is_relative_to(base):
            raise ValueError("Invalid storage key")

        return path

    def _s3_bucket(self) -> str:
        bucket = self.settings.S3_BUCKET.strip()
        if not bucket:
            raise ValueError("S3_BUCKET is required for the s3 backend")
        return bucket

    def _s3_client(self) -> Any:
        if self._s3 is not None:
            return self._s3

        self._s3_bucket()

        try:
            import boto3
        except ImportError as error:
            raise RuntimeError(
                "boto3 is required for the S3 backend; run 'uv add boto3'"
            ) from error

        kwargs: dict[str, Any] = {"region_name": self.settings.S3_REGION}
        if self.settings.S3_ENDPOINT_URL:
            kwargs["endpoint_url"] = self.settings.S3_ENDPOINT_URL
        if self.settings.S3_ACCESS_KEY_ID:
            kwargs["aws_access_key_id"] = self.settings.S3_ACCESS_KEY_ID
        if self.settings.S3_SECRET_ACCESS_KEY:
            kwargs["aws_secret_access_key"] = self.settings.S3_SECRET_ACCESS_KEY

        self._s3 = boto3.client("s3", **kwargs)
        return self._s3

    def url_for(self, key: str) -> str:
        if self.settings.UPLOAD_BACKEND == "s3":
            if self.settings.S3_PUBLIC_URL:
                return f"{self.settings.S3_PUBLIC_URL.rstrip('/')}/{key}"

            bucket = self.settings.S3_BUCKET
            if self.settings.S3_ENDPOINT_URL:
                endpoint = self.settings.S3_ENDPOINT_URL.rstrip("/")
                return f"{endpoint}/{bucket}/{key}"

            region = self.settings.S3_REGION
            return f"https://{bucket}.s3.{region}.amazonaws.com/{key}"

        base = self.settings.UPLOAD_BASE_URL.rstrip("/")
        return f"{base}/{key}" if base else key

    async def save(
        self,
        data: bytes,
        filename: str,
        content_type: str | None = None,
    ) -> StoredFile:
        safe_name, suffix = self._validate(filename, data)
        key = f"{uuid4().hex}{suffix}"

        if self.settings.UPLOAD_BACKEND == "local":
            path = self._local_path(key)

            def write() -> None:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)

            await asyncio.to_thread(write)

        elif self.settings.UPLOAD_BACKEND == "s3":
            bucket = self._s3_bucket()
            client = self._s3_client()
            await asyncio.to_thread(
                client.put_object,
                Bucket=bucket,
                Key=key,
                Body=data,
                ContentType=content_type or "application/octet-stream",
            )

        return StoredFile(
            key=key,
            url=self.url_for(key),
            filename=safe_name,
            size=len(data),
            content_type=content_type,
        )

    async def read(self, key: str) -> bytes:
        if self.settings.UPLOAD_BACKEND == "local":
            path = self._local_path(key)
            return await asyncio.to_thread(path.read_bytes)

        bucket = self._s3_bucket()
        client = self._s3_client()

        def get() -> bytes:
            response = client.get_object(Bucket=bucket, Key=key)
            body = response["Body"]
            try:
                return body.read()
            finally:
                body.close()

        return await asyncio.to_thread(get)

    async def delete(self, key: str) -> None:
        if self.settings.UPLOAD_BACKEND == "local":
            path = self._local_path(key)
            if not path.is_file():
                raise FileNotFoundError(key)
            await asyncio.to_thread(path.unlink)
            return

        bucket = self._s3_bucket()
        client = self._s3_client()
        await asyncio.to_thread(
            client.delete_object,
            Bucket=bucket,
            Key=key,
        )
