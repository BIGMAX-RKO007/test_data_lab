"""BoxApiSource 测试：fake session，不联网，不使用附件中的过期 key。"""

from __future__ import annotations

from test_data_lab.source import BoxApiSource, BoxSourceConfig


class FakeResponse:
    def __init__(self, *, json_data=None, content=b"", status=200):
        self._json = json_data or {}
        self.content = content
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._json


class FakeSession:
    def __init__(self):
        self.get_calls = []
        self.post_calls = []
        self.folder_payload = {
            "total_count": 1,
            "entries": [
                {"type": "file", "id": "123", "name": "test_data.csv", "size": 10, "modified_at": "2026", "sha1": "abc123"},
            ],
        }
        self.token_payload = {"access_token": "NEW_ACCESS_TOKEN", "refresh_token": "NEW_REFRESH_TOKEN"}

    def get(self, url, params=None, headers=None, timeout=None, allow_redirects=None):
        self.get_calls.append({"url": url, "params": params, "headers": headers, "timeout": timeout, "allow_redirects": allow_redirects})
        if url.endswith("/content"):
            return FakeResponse(content=b"BOX_BYTES")
        return FakeResponse(json_data=self.folder_payload)

    def post(self, url, data=None, headers=None, timeout=None):
        self.post_calls.append({"url": url, "data": data, "headers": headers, "timeout": timeout})
        return FakeResponse(json_data=self.token_payload)


def test_box_api_address_formats_and_bearer_content():
    # 参考 Box API：/folders/{id}/items + /files/{id}/content + Bearer。
    session = FakeSession()
    src = BoxApiSource(access_token="TOKEN", session=session, file_map={"test_data.csv": "123"})
    raw = src.read_bytes("test_data.csv")
    assert raw == b"BOX_BYTES"
    call = session.get_calls[-1]
    assert call["url"] == "https://api.box.com/2.0/files/123/content"
    assert call["headers"]["Authorization"] == "Bearer TOKEN"
    assert call["allow_redirects"] is True


def test_box_folder_items_format_and_list_files():
    # Box LIST：GET /2.0/folders/0/items?fields=id,name,type,size,modified_at,sha1。
    session = FakeSession()
    src = BoxApiSource(access_token="TOKEN", session=session)
    files = src.list_files()
    assert files[0].name == "test_data.csv"
    assert files[0].checksum == "abc123"
    assert files[0].checksum_algorithm == "sha1"
    call = session.get_calls[-1]
    assert call["url"] == "https://api.box.com/2.0/folders/0/items"
    assert "id" in call["params"]["fields"]
    assert "name" in call["params"]["fields"]
    assert "type" in call["params"]["fields"]
    assert call["params"]["limit"] == 100
    assert call["params"]["offset"] == 0


def test_box_find_file_id_by_name_without_file_map():
    # 无显式 file_map：递归 LIST 匹配 name，再取 /files/{id}/content。
    session = FakeSession()
    src = BoxApiSource(access_token="TOKEN", session=session)
    assert src.read_bytes("test_data.csv") == b"BOX_BYTES"
    assert session.get_calls[-1]["url"].endswith("/files/123/content")


def test_box_oauth_url_formats_and_refresh_token():
    # OAuth authorize URL + token endpoint；grant_type=refresh_token；不输出 secret。
    session = FakeSession()
    src = BoxApiSource(
        client_id="CID",
        client_secret="CSECRET",
        refresh_token="RTOKEN",
        session=session,
    )
    url = src.build_authorize_url(redirect_uri="https://app.box.com", state="s")
    assert url.startswith("https://account.box.com/api/oauth2/authorize?")
    assert "response_type=code" in url
    assert "client_id=CID" in url
    assert "redirect_uri=https%3A%2F%2Fapp.box.com" in url
    assert "CSECRET" not in url

    assert src.refresh_access_token() == "NEW_ACCESS_TOKEN"
    call = session.post_calls[-1]
    assert call["url"] == "https://api.box.com/oauth2/token"
    assert call["headers"]["Content-Type"] == "application/x-www-form-urlencoded"
    assert call["data"]["grant_type"] == "refresh_token"
    assert call["data"]["client_id"] == "CID"
    assert call["data"]["client_secret"] == "CSECRET"  # 只发给 Box token endpoint，不入日志/缓存 key
    assert "client_secret" not in src.cache_key
    assert "CSECRET" not in src.cache_key


def test_box_config_from_streamlit_secrets_file_format():
    # `.streamlit/secrets.toml` / `st.secrets` 字段；不是 env；不输出 secret。
    secrets = {
        "BOX_ACCESS_TOKEN": "LOCAL_TOKEN",
        "BOX_CLIENT_ID": "LOCAL_CID",
        "BOX_CLIENT_SECRET": "LOCAL_CSECRET",
        "BOX_REFRESH_TOKEN": "LOCAL_RTOKEN",
        "BOX_ROOT_FOLDER_ID": "50100799342",
        "BOX_REDIRECT_URI": "https://app.box.com",
        "BOX_OAUTH_TOKEN_URL": "https://api.box.com/oauth2/token",
        "BOX_OAUTH_AUTHORIZE_URL": "https://account.box.com/api/oauth2/authorize",
        "BOX_API_BASE_URL": "https://api.box.com/2.0",
        "BOX_FILE_MAP_JSON": '{"test_data.csv":"123"}',
    }
    src = BoxApiSource.from_secrets(secrets, session=FakeSession())
    assert src.access_token == "LOCAL_TOKEN"
    assert src.root_folder_id == "50100799342"
    assert src.file_map["test_data.csv"] == "123"
    assert src.redirect_uri == "https://app.box.com"
    assert "LOCAL_TOKEN" not in src.cache_key
    assert "LOCAL_CSECRET" not in src.describe().location


def test_box_config_from_env_and_no_secret_in_describe(monkeypatch):
    # 环境变量配置；describe/cache_key 不泄露 token/secret。
    monkeypatch.setenv("BOX_ACCESS_TOKEN", "ENV_TOKEN")
    monkeypatch.setenv("BOX_CLIENT_ID", "ENV_CID")
    monkeypatch.setenv("BOX_CLIENT_SECRET", "ENV_CSECRET")
    monkeypatch.setenv("BOX_ROOT_FOLDER_ID", "50100799342")
    monkeypatch.setenv("BOX_FILE_MAP_JSON", '{"test_data.csv":"123"}')
    src = BoxApiSource.from_env(session=FakeSession())
    assert src.root_folder_id == "50100799342"
    assert src.file_map["test_data.csv"] == "123"
    assert "ENV_TOKEN" not in src.cache_key
    assert "ENV_TOKEN" not in src.describe().location
    assert "ENV_CSECRET" not in repr(BoxSourceConfig(access_token="x", client_secret="y", refresh_token="z"))
