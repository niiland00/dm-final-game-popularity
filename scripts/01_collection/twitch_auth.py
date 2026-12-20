"""IGDB 與 Twitch Helix 共用的認證：兩者都收同一組 app access token。

需要環境變數：
    TWITCH_CLIENT_ID      Twitch 開發者應用程式的 Client ID
    TWITCH_CLIENT_SECRET  同一個應用程式的 Client Secret
"""

import os

import requests

KEYS = ("TWITCH_CLIENT_ID", "TWITCH_CLIENT_SECRET")
TOKEN_URL = "https://id.twitch.tv/oauth2/token"


def app_session() -> requests.Session:
    """回傳帶好認證標頭的 session。"""
    client_id, client_secret = (os.environ[key] for key in KEYS)
    resp = requests.post(
        TOKEN_URL,
        params={
            "client_id": client_id,
            "client_secret": client_secret,
            "grant_type": "client_credentials",
        },
        timeout=30,
    )
    resp.raise_for_status()
    session = requests.Session()
    session.headers.update(
        {
            "Client-ID": client_id,
            "Authorization": f"Bearer {resp.json()['access_token']}",
        }
    )
    return session
