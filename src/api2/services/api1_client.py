from __future__ import annotations

from typing import Any, BinaryIO

import httpx


class Api1RequestError(Exception):
    """Raised when API-1 request fails or returns invalid payload."""


class Api1Client:
    def __init__(self, base_url: str, predict_path: str, timeout_seconds: float) -> None:
        self._base_url = base_url.rstrip("/")
        self._predict_path = predict_path
        self._timeout = timeout_seconds

    @property
    def endpoint(self) -> str:
        return f"{self._base_url}{self._predict_path}"

    async def _get_json(self, path: str) -> dict[str, Any]:
        url = f"{self._base_url}{path}"
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.get(url)
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise Api1RequestError(f"API-1 request failed: {exc}") from exc
        try:
            payload = response.json()
        except ValueError as exc:
            raise Api1RequestError("API-1 returned non-JSON response.") from exc
        if not isinstance(payload, dict):
            raise Api1RequestError("API-1 response must be a JSON object.")
        return payload

    async def _post_csv(
        self,
        path: str,
        file_obj: BinaryIO,
        filename: str,
        content_type: str | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        file_content_type = content_type or "text/csv"
        files = {"file": (filename, file_obj, file_content_type)}

        url = f"{self._base_url}{path}"

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(url, files=files, params=params)
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise Api1RequestError(f"API-1 request failed: {exc}") from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise Api1RequestError("API-1 returned non-JSON response.") from exc

        if not isinstance(payload, dict):
            raise Api1RequestError("API-1 response must be a JSON object.")

        return payload

    async def predict_csv(
        self,
        file_obj: BinaryIO,
        filename: str,
        content_type: str | None = None,
        model: str | None = None,
        include_predictions: bool = False,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"include_predictions": str(include_predictions).lower()}
        if model:
            params["model"] = model
        return await self._post_csv(
            path=self._predict_path,
            file_obj=file_obj,
            filename=filename,
            content_type=content_type,
            params=params,
        )

    async def predict_csv_all(
        self,
        file_obj: BinaryIO,
        filename: str,
        content_type: str | None = None,
        include_predictions: bool = False,
    ) -> dict[str, Any]:
        return await self._post_csv(
            path="/predict_csv_all",
            file_obj=file_obj,
            filename=filename,
            content_type=content_type,
            params={"include_predictions": str(include_predictions).lower()},
        )

    async def evaluate_csv(
        self,
        file_obj: BinaryIO,
        filename: str,
        content_type: str | None = None,
        model: str | None = None,
    ) -> dict[str, Any]:
        params = {"model": model} if model else None
        return await self._post_csv(
            path="/evaluate_csv",
            file_obj=file_obj,
            filename=filename,
            content_type=content_type,
            params=params,
        )

    async def evaluate_csv_all(
        self,
        file_obj: BinaryIO,
        filename: str,
        content_type: str | None = None,
    ) -> dict[str, Any]:
        return await self._post_csv(
            path="/evaluate_csv_all",
            file_obj=file_obj,
            filename=filename,
            content_type=content_type,
            params=None,
        )

    async def list_models(self) -> dict[str, Any]:
        return await self._get_json("/models")

    async def health(self) -> dict[str, Any]:
        return await self._get_json("/health")

    async def reload_models(self) -> dict[str, Any]:
        url = f"{self._base_url}/reload_models"
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(url)
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise Api1RequestError(f"API-1 request failed: {exc}") from exc
        try:
            payload = response.json()
        except ValueError as exc:
            raise Api1RequestError("API-1 returned non-JSON response.") from exc
        if not isinstance(payload, dict):
            raise Api1RequestError("API-1 response must be a JSON object.")
        return payload
