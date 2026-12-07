"""Box API source：参考 Box OAuth + REST API 地址格式；不硬编码过期密钥。

地址格式（参考，不含真实 secret）：
- OAuth authorize: GET https://account.box.com/api/oauth2/authorize
  query: response_type=code&client_id=...&redirect_uri=...
- OAuth token: POST https://api.box.com/oauth2/token
  content-type: application/x-www-form-urlencoded
  grant_type=authorization_code&client_id=...&client_secret=...&code=... 或
  grant_type=refresh_token&client_id=...&client_secret=...&refresh_token=...
- 列目录: GET https://api.box.com/2.0/folders/{folder_id}/items
  query: fields=id,name,type,size,modified_at,sha1&offset=0&limit=100；root folder_id=0
- 取文件: GET https://api.box.com/2.0/files/{file_id}/content
  Authorization: Bearer ACCESS_TOKEN；follow redirects

secrets 只从参数/环境变量/.streamlit/secrets.toml（本地）注入；不写入仓库；不输出 token。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import requests

from ..errors import SourceError
from ..model import RawFile, SourceInfo

BOX_API_BASE_URL = "https://api.box.com/2.0"
BOX_OAUTH_AUTHORIZE_URL = "https://account.box.com/api/oauth2/authorize"
BOX_OAUTH_TOKEN_URL = "https://api.box.com/oauth2/token"
BOX_DEFAULT_REDIRECT_URI = "https://app.box.com"
BOX_DEFAULT_FIELDS = "id,name,type,size,modified_at,sha1"
BOX_ROOT_FOLDER_ID = "0"


def _dotenv_values() -> dict[str, str]:
    """读取项目 `.env`；`.env` 不过滤；简单 KEY=VALUE；不打印值；不覆盖真实环境变量。"""
    candidates = [Path.cwd() / ".env", Path(__file__).resolve().parents[2] / ".env"]
    values: dict[str, str] = {}
    for path in candidates:
        try:
            if not path.is_file():
                continue
            for line in path.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#") or "=" not in stripped:
                    continue
                key, value = stripped.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key:
                    values[key] = value
        except OSError:
            continue
    return values


def _env(*names: str, default: str | None = None) -> str | None:
    """读取环境变量；不打印值；环境变量优先，其次 `.env`。"""
    dotenv = _dotenv_values()
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
        value = dotenv.get(name)
        if value:
            return value
    return default


def _secret(mapping: Any, *names: str, default: Any = None) -> Any:
    """从 Streamlit `st.secrets` / mapping 读取；mapping 优先，再回退环境变量；不打印值。"""
    for name in names:
        try:
            if name in mapping:
                value = mapping[name]
                if value not in (None, ""):
                    return value
        except (TypeError, KeyError):
            pass
    dotenv = _dotenv_values()
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
        value = dotenv.get(name)
        if value:
            return value
    return default


@dataclass
class BoxSourceConfig:
    """Box source 配置；secret 字段不 repr；不提交真实值。"""

    access_token: str | None = field(default=None, repr=False)
    client_id: str | None = field(default=None, repr=False)
    client_secret: str | None = field(default=None, repr=False)
    refresh_token: str | None = field(default=None, repr=False)
    root_folder_id: str = BOX_ROOT_FOLDER_ID
    api_base_url: str = BOX_API_BASE_URL
    oauth_token_url: str = BOX_OAUTH_TOKEN_URL
    oauth_authorize_url: str = BOX_OAUTH_AUTHORIZE_URL
    redirect_uri: str = BOX_DEFAULT_REDIRECT_URI
    timeout_seconds: float = 30.0
    # 可选：相对路径 -> Box file id 显式映射；没有映射则递归 LIST 匹配 name。
    file_map: dict[str, str] = field(default_factory=dict, repr=False)
    # 可选：Box root 下的 base_path 前缀。
    base_path: str = ""

    @classmethod
    def from_env(cls) -> "BoxSourceConfig":
        """从环境变量读取；支持 BOX_*；不读取/打印 secrets 文件内容。"""
        file_map_json = _env("BOX_FILE_MAP_JSON", "BOX_FILE_MAP", default="{}") or "{}"
        try:
            file_map = json.loads(file_map_json)
            if not isinstance(file_map, dict):
                file_map = {}
        except json.JSONDecodeError:
            file_map = {}

        return cls(
            access_token=_env("BOX_ACCESS_TOKEN", "BOX_BEARER_TOKEN", "box_access_token"),
            client_id=_env("BOX_CLIENT_ID", "box_client_id"),
            client_secret=_env("BOX_CLIENT_SECRET", "box_client_secret"),
            refresh_token=_env("BOX_REFRESH_TOKEN", "box_refresh_token"),
            root_folder_id=_env("BOX_ROOT_FOLDER_ID", "box_root_folder_id", default=BOX_ROOT_FOLDER_ID) or BOX_ROOT_FOLDER_ID,
            api_base_url=_env("BOX_API_BASE_URL", default=BOX_API_BASE_URL) or BOX_API_BASE_URL,
            oauth_token_url=_env("BOX_OAUTH_TOKEN_URL", default=BOX_OAUTH_TOKEN_URL) or BOX_OAUTH_TOKEN_URL,
            oauth_authorize_url=_env("BOX_OAUTH_AUTHORIZE_URL", default=BOX_OAUTH_AUTHORIZE_URL) or BOX_OAUTH_AUTHORIZE_URL,
            redirect_uri=_env("BOX_REDIRECT_URI", default=BOX_DEFAULT_REDIRECT_URI) or BOX_DEFAULT_REDIRECT_URI,
            timeout_seconds=float(_env("BOX_TIMEOUT_SECONDS", default="30") or "30"),
            file_map={str(k): str(v) for k, v in file_map.items()},
            base_path=_env("BOX_BASE_PATH", default="") or "",
        )

    @classmethod
    def from_secrets(cls, secrets: Any) -> "BoxSourceConfig":
        """从 `.streamlit/secrets.toml` / `st.secrets` 读取；mapping 优先，再回退环境变量；不打印 secret。"""
        file_map_json = _secret(secrets, "BOX_FILE_MAP_JSON", "BOX_FILE_MAP", default="{}") or "{}"
        try:
            file_map = json.loads(file_map_json) if isinstance(file_map_json, str) else file_map_json
            if not isinstance(file_map, dict):
                file_map = {}
        except json.JSONDecodeError:
            file_map = {}

        timeout = _secret(secrets, "BOX_TIMEOUT_SECONDS", default="30") or "30"
        root_folder_id = _secret(secrets, "BOX_ROOT_FOLDER_ID", "box_root_folder_id", default=BOX_ROOT_FOLDER_ID)
        return cls(
            access_token=_secret(secrets, "BOX_ACCESS_TOKEN", "BOX_BEARER_TOKEN", "box_access_token"),
            client_id=_secret(secrets, "BOX_CLIENT_ID", "box_client_id"),
            client_secret=_secret(secrets, "BOX_CLIENT_SECRET", "box_client_secret"),
            refresh_token=_secret(secrets, "BOX_REFRESH_TOKEN", "box_refresh_token"),
            root_folder_id=str(root_folder_id or BOX_ROOT_FOLDER_ID),
            api_base_url=str(_secret(secrets, "BOX_API_BASE_URL", default=BOX_API_BASE_URL) or BOX_API_BASE_URL),
            oauth_token_url=str(_secret(secrets, "BOX_OAUTH_TOKEN_URL", default=BOX_OAUTH_TOKEN_URL) or BOX_OAUTH_TOKEN_URL),
            oauth_authorize_url=str(_secret(secrets, "BOX_OAUTH_AUTHORIZE_URL", default=BOX_OAUTH_AUTHORIZE_URL) or BOX_OAUTH_AUTHORIZE_URL),
            redirect_uri=str(_secret(secrets, "BOX_REDIRECT_URI", default=BOX_DEFAULT_REDIRECT_URI) or BOX_DEFAULT_REDIRECT_URI),
            timeout_seconds=float(timeout),
            file_map={str(k): str(v) for k, v in file_map.items()},
            base_path=str(_secret(secrets, "BOX_BASE_PATH", default="") or ""),
        )


class BoxApiSource:
    """Box API source；只取原始 bytes；不解析；不渲染；不输出 secret。"""

    def __init__(
        self,
        access_token: str | None = None,
        *,
        client_id: str | None = None,
        client_secret: str | None = None,
        refresh_token: str | None = None,
        root_folder_id: str | None = None,
        api_base_url: str | None = None,
        oauth_token_url: str | None = None,
        oauth_authorize_url: str | None = None,
        redirect_uri: str | None = None,
        timeout_seconds: float | None = None,
        file_map: dict[str, str] | None = None,
        base_path: str = "",
        session: requests.Session | Any | None = None,
        config: BoxSourceConfig | None = None,
    ) -> None:
        cfg = config or BoxSourceConfig()
        self.access_token = access_token or cfg.access_token
        self.client_id = client_id or cfg.client_id
        self.client_secret = client_secret or cfg.client_secret
        self.refresh_token = refresh_token or cfg.refresh_token
        self.root_folder_id = root_folder_id if root_folder_id is not None else (cfg.root_folder_id or BOX_ROOT_FOLDER_ID)
        self.api_base_url = (api_base_url if api_base_url is not None else cfg.api_base_url or BOX_API_BASE_URL).rstrip("/")
        self.oauth_token_url = oauth_token_url if oauth_token_url is not None else (cfg.oauth_token_url or BOX_OAUTH_TOKEN_URL)
        self.oauth_authorize_url = oauth_authorize_url if oauth_authorize_url is not None else (cfg.oauth_authorize_url or BOX_OAUTH_AUTHORIZE_URL)
        self.redirect_uri = redirect_uri if redirect_uri is not None else (cfg.redirect_uri or BOX_DEFAULT_REDIRECT_URI)
        self.timeout_seconds = timeout_seconds if timeout_seconds is not None else cfg.timeout_seconds
        self.file_map = {self._norm(k): v for k, v in (file_map or cfg.file_map or {}).items()}
        self.base_path = self._norm(base_path or cfg.base_path or "")
        self.session = session or requests.Session()
        self._file_id_cache: dict[str, str] = {}

    # ------------------------- 工厂 -------------------------
    @classmethod
    def from_env(cls, session: requests.Session | Any | None = None) -> "BoxApiSource":
        """从 BOX_* 环境变量构造；不提交 secrets。"""
        return cls(config=BoxSourceConfig.from_env(), session=session)

    @classmethod
    def from_streamlit(
        cls,
        secrets: Any | None = None,
        session: requests.Session | Any | None = None,
    ) -> "BoxApiSource":
        """从 `.streamlit/secrets.toml` / `st.secrets` 构造；测试环境可先放 placeholder，后替换为可用 secret。"""
        if secrets is None:
            import streamlit as st

            secrets = st.secrets
        return cls(config=BoxSourceConfig.from_secrets(secrets), session=session)

    @classmethod
    def from_secrets(cls, secrets: Any, session: requests.Session | Any | None = None) -> "BoxApiSource":
        """从 mapping 构造；不要求环境变量；不打印 secret。"""
        return cls(config=BoxSourceConfig.from_secrets(secrets), session=session)

    # ------------------------- OAuth 地址格式 -------------------------
    def build_authorize_url(self, *, redirect_uri: str | None = None, state: str | None = None) -> str:
        """参考 Box OAuth authorize URL；不含 secret；redirect_uri 可从 `.streamlit/secrets.toml` 读取。"""
        query = {
            "response_type": "code",
            "client_id": self.client_id or "",
            "redirect_uri": redirect_uri or self.redirect_uri,
        }
        if state is not None:
            query["state"] = state
        return f"{self.oauth_authorize_url}?{urlencode(query)}"

    def exchange_authorization_code(self, *, code: str, redirect_uri: str | None = None) -> dict[str, Any]:
        """POST /oauth2/token grant_type=authorization_code；redirect_uri 可从配置读取；返回 token 响应；不打印 secret。"""
        return self._post_oauth_token(
            {
                "grant_type": "authorization_code",
                "client_id": self.client_id or "",
                "client_secret": self.client_secret or "",
                "code": code,
                "redirect_uri": redirect_uri or self.redirect_uri,
            }
        )

    def refresh_access_token(self) -> str:
        """POST /oauth2/token grant_type=refresh_token；更新 access_token；过期 key 不可用时需要新 token。"""
        if not (self.client_id and self.client_secret and self.refresh_token):
            raise SourceError("Box refresh_token grant requires client_id, client_secret, refresh_token")
        data = self._post_oauth_token(
            {
                "grant_type": "refresh_token",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "refresh_token": self.refresh_token,
            }
        )
        access_token = data.get("access_token")
        if not access_token:
            raise SourceError("Box refresh_token grant did not return access_token")
        self.access_token = str(access_token)
        if data.get("refresh_token"):
            self.refresh_token = str(data["refresh_token"])
        return self.access_token

    def _post_oauth_token(self, data: dict[str, Any]) -> dict[str, Any]:
        try:
            response = self.session.post(
                self.oauth_token_url,
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise SourceError("Box OAuth token response is not JSON object")
            return payload
        except SourceError:
            raise
        except Exception as exc:
            raise SourceError(f"Box OAuth token request failed: {type(exc).__name__}") from exc

    # ------------------------- Source 协议 -------------------------
    def read_bytes(self, name: str) -> bytes:
        """读取 Box 文件原始字节；GET /2.0/files/{file_id}/content；follow redirects。"""
        file_id = self._file_id_for_name(name)
        url = f"{self.api_base_url}/files/{file_id}/content"
        try:
            response = self.session.get(
                url,
                headers=self._auth_headers(),
                timeout=self.timeout_seconds,
                allow_redirects=True,
            )
            response.raise_for_status()
            return response.content
        except Exception as exc:
            raise SourceError(f"cannot read Box file {name!r} (file_id={file_id}): {type(exc).__name__}") from exc

    def read_asset(self, name: str) -> bytes:
        """读取额外资产，如 test_data.files/stylesheet.css / imageNNN.png。"""
        return self.read_bytes(name)

    def list_files(self) -> list[RawFile]:
        """递归 LIST Box folder；保留相对路径；不输出 token。"""
        files = self._list_folder(self.root_folder_id, prefix="")
        return sorted(files, key=lambda f: f.name)

    def describe(self) -> SourceInfo:
        location = f"{self.api_base_url}/folders/{self.root_folder_id}"
        if self.base_path:
            location += f"/{self.base_path}"
        return SourceInfo(kind="box", location=location, sis=False)

    @property
    def cache_key(self) -> str:
        # 不把 token/client_secret/refresh_token 放进缓存 key。
        return f"box:{self.api_base_url}:{self.root_folder_id}:{self.base_path}"

    # ------------------------- 内部 -------------------------
    def _auth_headers(self) -> dict[str, str]:
        token = self._ensure_access_token()
        return {"Authorization": f"Bearer {token}"}

    def _ensure_access_token(self) -> str:
        if self.access_token:
            return self.access_token
        if self.client_id and self.client_secret and self.refresh_token:
            return self.refresh_access_token()
        raise SourceError("Box API requires access_token or refresh_token grant; no expired key is bundled")

    def _file_id_for_name(self, name: str) -> str:
        key = self._norm(name)
        if key in self.file_map:
            return self.file_map[key]
        # 如果传入 Box file id（纯数字），直接读取。
        if key.isdigit():
            return key
        if key in self._file_id_cache:
            return self._file_id_cache[key]
        # 重新遍历 entries 建 id cache。
        self._file_id_cache.clear()
        self._scan_file_ids(self.root_folder_id, prefix="")
        if key in self._file_id_cache:
            return self._file_id_cache[key]
        raise SourceError(f"cannot find Box file by name {name!r} under folder {self.root_folder_id}")

    def _scan_file_ids(self, folder_id: str, prefix: str) -> None:
        for item in self._iter_folder_entries(folder_id):
            name = str(item.get("name", ""))
            rel = self._norm(f"{prefix}/{name}" if prefix else name)
            if item.get("type") == "file":
                self._file_id_cache[rel] = str(item.get("id"))
            elif item.get("type") == "folder":
                self._scan_file_ids(str(item.get("id")), rel)

    def _list_folder(self, folder_id: str, prefix: str = "") -> list[RawFile]:
        out: list[RawFile] = []
        for item in self._iter_folder_entries(folder_id):
            name = str(item.get("name", ""))
            rel = self._norm(f"{prefix}/{name}" if prefix else name)
            if item.get("type") == "file":
                out.append(
                    RawFile(
                        name=rel,
                        size=int(item.get("size") or 0),
                        last_modified=str(item.get("modified_at") or ""),
                        checksum=str(item.get("sha1") or ""),
                        checksum_algorithm="sha1" if item.get("sha1") else "",
                    )
                )
                self._file_id_cache[rel] = str(item.get("id"))
            elif item.get("type") == "folder":
                out.extend(self._list_folder(str(item.get("id")), rel))
        return out

    def _iter_folder_entries(self, folder_id: str):
        offset = 0
        limit = 100
        while True:
            url = f"{self.api_base_url}/folders/{folder_id}/items"
            params = {"fields": BOX_DEFAULT_FIELDS, "offset": offset, "limit": limit}
            try:
                response = self.session.get(
                    url,
                    params=params,
                    headers=self._auth_headers(),
                    timeout=self.timeout_seconds,
                )
                response.raise_for_status()
                payload = response.json()
            except Exception as exc:
                raise SourceError(f"cannot LIST Box folder {folder_id}: {type(exc).__name__}") from exc
            entries = payload.get("entries", []) if isinstance(payload, dict) else []
            for item in entries:
                yield item
            total = int(payload.get("total_count", len(entries))) if isinstance(payload, dict) else len(entries)
            offset += len(entries)
            if not entries or offset >= total:
                break

    @staticmethod
    def _norm(name: str) -> str:
        return (name or "").replace("\\", "/").strip("/").lstrip("@")
