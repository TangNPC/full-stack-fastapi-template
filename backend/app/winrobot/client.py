"""
影刀 Winrobot API 认证模块
"""
import socket
from typing import Any

import requests

from app.core.config import settings
from app.crypto import encrypt_password


class YDAccountAuthenticator:
    """影刀API认证处理器"""

    BASE_API_URL = "https://api.yingdao.com/oauth/token"

    def __init__(self, username: str, password: str, auth_token: str = "c25zOlQ3c3ZGY0lMNGZvUGoxajk"):
        self.username = username
        self._password = password
        self.auth_token = auth_token
        self._session = requests.Session()
        self._session.verify = settings.WINROBOT_SSL_VERIFY

    def _encrypt_password(self) -> str:
        return encrypt_password(self._password)

    def _default_headers(self) -> dict[str, str]:
        return {
            "Host": "api.yingdao.com",
            "timezone": "%2b08%3a00",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept": "application/json, text/plain, */*",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
            "Accept-Encoding": "gzip, deflate, br, zstd",
            "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
            "authorization": f"Basic {self.auth_token}",
        }

    def _handle_response(self, response: requests.Response) -> dict[str, Any]:
        content = response.text.strip()
        if content.startswith("{") and content.endswith("}"):
            return response.json()
        raise ValueError(f"无效的响应格式: {content[:200]}")

    def get_token(self) -> dict[str, Any]:
        data = {
            "username": self.username,
            "password": self._encrypt_password(),
            "grant_type": "password",
            "scope": "all",
            "crypt": "metal",
        }
        try:
            response = self._session.post(
                url=self.BASE_API_URL,
                headers=self._default_headers(),
                data=data,
                timeout=10,
            )
            response.raise_for_status()
            return self._handle_response(response)
        except requests.exceptions.RequestException as re:
            msg = f"请求失败: {re}"
            if re.response is not None:
                msg += f" | 状态码: {re.response.status_code}"
                msg += f" | 响应: {re.response.text[:300]}"
            raise ValueError(msg)

    def verify_login(self) -> dict[str, Any]:
        result = self.get_token()
        if "access_token" not in result:
            raise ValueError(f"登录失败: {result.get('error_description', result)}")
        return {
            "access_token": result["access_token"],
            "expires_in": result.get("expires_in", 7200),
            "token_type": result.get("token_type", "Bearer"),
        }

    def close(self):
        self._session.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


def verify_yd_account(username: str, password: str) -> dict[str, Any]:
    with YDAccountAuthenticator(username, password) as auth:
        return auth.verify_login()


def get_yd_user_info(access_token: str) -> dict[str, Any]:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
    except OSError:
        local_ip = "192.168.56.1"

    url = "https://api.winrobot360.com/api/rpa/user/v1/info"
    headers = {
        "Host": "api.winrobot360.com",
        "timezone": "%2b08%3a00",
        "ipv4": local_ip,
        "Accept-Language": "zh-CN,zh;q=1",
        "Authorization": f"bearer {access_token}",
        "Accept": "application/json, text/json, text/x-json, text/javascript, application/xml, text/xml",
        "User-Agent": "RestSharp/107.3.0.0",
        "Accept-Encoding": "gzip, deflate, br",
    }
    try:
        response = requests.get(
            url,
            headers=headers,
            timeout=10,
            verify=settings.WINROBOT_SSL_VERIFY,
        )
        response.raise_for_status()
        data = response.json()
        if data.get("success") and data.get("data"):
            return {
                "userAccount": data["data"].get("userAccount"),
                "userPhone": data["data"].get("userPhone"),
                "userEmail": data["data"].get("userEmail"),
            }
        raise ValueError(f"获取用户信息失败: {data.get('message', '未知错误')}")
    except requests.exceptions.RequestException as e:
        raise ValueError(f"获取用户信息失败: {e}")
