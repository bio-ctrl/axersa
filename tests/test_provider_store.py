import sqlite3

from cryptography.fernet import Fernet

from axersa.provider_store import ProviderStore


def test_provider_tokens_are_encrypted_and_list_metadata_only(tmp_path):
    key = Fernet.generate_key().decode()
    database = tmp_path / "providers.sqlite3"
    store = ProviderStore(database, key)
    secret_access = "secret-provider-access-token-not-for-db"
    secret_refresh = "secret-provider-refresh-token-not-for-db"
    store.save_tokens(
        "oura",
        "subject-oura",
        {
            "access_token": secret_access,
            "refresh_token": secret_refresh,
            "expires_at": 1_900_000_000,
        },
        ["daily"],
    )
    assert store.get_tokens("oura", "subject-oura")["access_token"] == secret_access
    assert store.list_connections("subject-oura")[0]["provider"] == "oura"
    with sqlite3.connect(database) as connection:
        raw = connection.execute(
            "SELECT encrypted_bundle FROM provider_tokens"
        ).fetchone()[0]
    assert secret_access.encode() not in raw
    assert secret_refresh.encode() not in raw


def test_oauth_state_is_single_use_provider_scoped_and_expires(tmp_path):
    store = ProviderStore(tmp_path / "providers.sqlite3", Fernet.generate_key().decode())
    store.save_oauth_state("state-abc-123", "oura", "subject-1", "pkce-verifier")
    result = store.consume_oauth_state("state-abc-123", "oura")
    assert result == {
        "provider": "oura",
        "subject_id": "subject-1",
        "verifier": "pkce-verifier",
    }
    assert store.consume_oauth_state("state-abc-123", "oura") is None

    store.save_oauth_state("state-dex-123", "dexcom", "subject-2", None, ttl_seconds=-1)
    assert store.consume_oauth_state("state-dex-123", "dexcom") is None
