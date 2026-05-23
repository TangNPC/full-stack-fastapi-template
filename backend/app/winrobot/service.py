"""影刀 Winrobot 服务层 — 外部 API 调用在线程池中运行。"""
import base64
import hashlib
import hmac
import io
import json
import logging
import re
import uuid
import zipfile
from datetime import datetime, timedelta
from functools import partial

import requests
from fastapi import UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.time import now_in_app_timezone
from app.winrobot.exceptions import (
    WinrobotAuthError,
    WinrobotBadRequest,
    WinrobotExternalError,
)
from app.yd_accounts.models import YDAccount
from app.winrobot.client import verify_yd_account

logger = logging.getLogger("xbot.winrobot")

WINROBOT_API_BASE = "https://api.winrobot360.com"
YINGDAO_API_BASE = "https://api.yingdao.com"


def _ssl_verify() -> bool:
    return settings.WINROBOT_SSL_VERIFY


# ── Sync helpers (called in thread pool) ───────────────────────────────

def _get_winrobot_headers(access_token: str) -> dict:
    return {
        "Host": "api.winrobot360.com",
        "timezone": "%2b08%3a00",
        "ipv4": "192.168.56.1",
        "Accept-Language": "zh-CN,zh;q=1",
        "Authorization": f"bearer {access_token}",
        "Accept": "application/json, text/json, text/x-json, text/javascript, application/xml, text/xml",
        "User-Agent": "RestSharp/107.3.0.0",
        "Accept-Encoding": "gzip, deflate, br",
        "Content-Type": "application/json; charset=utf-8",
    }


def _format_app(app: dict) -> dict:
    return {
        "app_id": app.get("appId"),
        "version_id": app.get("versionId"),
        "name": app.get("appName"),
        "description": app.get("description", ""),
        "icon": app.get("icon", ""),
        "authority": app.get("authority", ""),
        "version_status": app.get("versionStatus", ""),
        "uia_type": app.get("uiaType", ""),
        "developer_count": app.get("developerCount", 0),
        "develop_version": app.get("developVersion", ""),
        "current_version": app.get("currentVersion", ""),
        "app_status": app.get("appStatus", ""),
        "develop_time": app.get("developTime", ""),
        "update_time": app.get("updateTime", ""),
        "lock": app.get("lock", False),
    }


def _refresh_token_sync(yd_account: YDAccount, session=None) -> bool:
    """刷新影刀账号 access_token (在线程池中运行)"""
    try:
        password = yd_account.get_decrypted_password()
        result = verify_yd_account(yd_account.username, password)
        yd_account.access_token = result["access_token"]
        yd_account.token_expires_at = now_in_app_timezone() + timedelta(
            seconds=result.get("expires_in", 7200)
        )
        if session:
            session.add(yd_account)
            session.commit()
        return True
    except Exception as e:
        logger.error(f"刷新Token失败: {e}")
        return False


def _raise_external(message: str) -> None:
    raise WinrobotExternalError(message)


def _call_winrobot_api_sync(
    url: str, yd_account: YDAccount, payload: dict, session=None,
) -> dict:
    """调用影刀API并自动处理token过期 (在线程池中运行)"""
    try:
        resp = requests.post(
            url,
            headers=_get_winrobot_headers(yd_account.access_token),
            json=payload,
            timeout=30,
            verify=_ssl_verify(),
        )
        if resp.status_code == 200:
            data = resp.json()
            if data.get("code") == 401 or data.get("msg") == "登录过期":
                logger.warning("Token过期，刷新中...")
                if _refresh_token_sync(yd_account, session):
                    resp = requests.post(
                        url,
                        headers=_get_winrobot_headers(yd_account.access_token),
                        json=payload,
                        timeout=30,
                        verify=_ssl_verify(),
                    )
                    if resp.status_code == 200:
                        data = resp.json()
            success = data.get("success") or data.get("code") == 200
            if success:
                apps = data.get("data", [])
                page_info = data.get("page", {})
                return {
                    "results": [_format_app(a) for a in apps],
                    "count": page_info.get("total", len(apps)),
                }
            if data.get("code") == 401 or data.get("msg") == "登录过期":
                raise WinrobotAuthError("影刀账号令牌已过期，请重新登录")
            raise WinrobotExternalError(data.get("msg", "影刀API未知错误"))
        raise WinrobotExternalError(f"影刀API请求失败: {resp.status_code}")
    except requests.exceptions.Timeout:
        raise WinrobotExternalError("影刀API请求超时")
    except requests.exceptions.RequestException as e:
        logger.error(f"调用影刀API失败: {e}")
        raise WinrobotExternalError(f"调用影刀API失败: {e}")


def _generate_sign(params: dict) -> str:
    payload = json.dumps(
        dict(sorted(params.items())), separators=(",", ":"), ensure_ascii=False,
    )
    secret = (
        "uUJRpnH9zEDE6abW3yITd5oBB9LTbUTTn/t7dBxiNca+HwE7+dmwi9RoBKZiJDgHgTQxldRRKXALeUsfuA6DQQ=="
    )
    sig = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest()
    return base64.b64encode(sig).decode()


def _import_pipeline_sync(
    app_detail: dict | None,
    write_yd_account: YDAccount,
    app_id: str,
    app_name: str,
    use_running_detail: bool = False,
) -> dict:
    """导入/迁移应用流水线 (在线程池中运行)"""
    new_app_id = str(uuid.uuid4())

    if use_running_detail:
        req_id = str(uuid.uuid4())
        sign_data = {
            "Xybot-Client-RequestId": req_id, "appId": app_id, "env": "online",
        }
        sign = _generate_sign(sign_data)
        run_headers = {
            "Xybot-Client-RequestId": req_id,
            "sign": sign,
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"bearer {write_yd_account.access_token}",
            "User-Agent": "RestSharp/107.3.0.0",
        }
        try:
            run_resp = requests.post(
                f"{WINROBOT_API_BASE}/api/client/run/appRunningDetail",
                headers=run_headers,
                data=json.dumps(sign_data, separators=(",", ":")),
                timeout=15, verify=_ssl_verify(),
            )
            run_resp.raise_for_status()
            run_data = run_resp.json()
            app_detail = run_data.get("data", {})
            if not app_detail:
                _raise_external("获取应用运行详情失败")
        except requests.RequestException as e:
            raise WinrobotExternalError(f"获取应用运行详情失败: {e}")

    if not app_detail:
        raise WinrobotExternalError("应用详情数据为空")

    package_bot_url = app_detail.get("packageBotUrl", "")
    package_schema_url = app_detail.get("packageSchemaUrl", "")

    if not package_bot_url or not package_schema_url:
        raise WinrobotExternalError("应用包URL不存在")

    try:
        bot_resp = requests.get(package_bot_url, verify=_ssl_verify())
        bot_resp.raise_for_status()
        bot_content = bot_resp.content

        json_resp = requests.get(package_schema_url, verify=_ssl_verify())
        json_resp.raise_for_status()
        json_content = json_resp.content

        json_data = json.loads(json_content)
        extra_info = json.loads(json_data.get("extraInfo", "{}"))
        internal_deps = json_data.get("internaldependencies", {})
        external_deps = json_data.get("external_dependencies", {})
        old_uuid = json_data.get("uuid", "")
        if "uuid" in json_data:
            json_data["uuid"] = new_app_id
        json_content = json.dumps(json_data, ensure_ascii=False).encode("utf-8")

        output_buffer = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(bot_content), "r") as zip_in:
            with zipfile.ZipFile(output_buffer, "w", zipfile.ZIP_DEFLATED) as zip_out:
                for item in zip_in.namelist():
                    file_data = zip_in.read(item)
                    if item.endswith("package.json"):
                        pkg = json.loads(file_data)
                        if pkg.get("uuid") == old_uuid:
                            pkg["uuid"] = new_app_id
                            file_data = json.dumps(
                                pkg, ensure_ascii=False,
                            ).encode("utf-8")
                    zip_out.writestr(item, file_data)
        bot_content = output_buffer.getvalue()
    except requests.RequestException as e:
        raise WinrobotExternalError(f"下载应用包失败: {e}")
    except json.JSONDecodeError as e:
        raise WinrobotBadRequest(f"解析 package.json 失败: {e}")

    assign_url = f"{WINROBOT_API_BASE}/api/client/app/file/assignUploadUrl"
    write_headers = _get_winrobot_headers(write_yd_account.access_token)

    try:
        bot_assign = requests.post(
            assign_url, headers=write_headers,
            json={"appId": new_app_id, "appType": "app", "version": "", "isBot": True},
            verify=_ssl_verify(),
        )
        bot_assign.raise_for_status()
        bot_upload_url = bot_assign.json().get("data", {}).get("uploadUrl")
        encoded = base64.b64encode(bot_content).decode("utf-8")
        requests.put(bot_upload_url, data=base64.b64decode(encoded), verify=_ssl_verify())

        json_assign = requests.post(
            assign_url, headers=write_headers,
            json={"appId": new_app_id, "appType": "app", "version": "", "isBot": False},
            verify=_ssl_verify(),
        )
        json_assign.raise_for_status()
        json_upload_data = json_assign.json().get("data", {})
        json_upload_url = json_upload_data.get("uploadUrl")
        json_file_md5 = json_upload_data.get("fileKeyMd5")
        requests.put(
            json_upload_url, data=json_content,
            headers={"Content-Type": "application/json; charset=utf-8"},
            verify=_ssl_verify(),
        )
    except requests.RequestException as e:
        raise WinrobotExternalError(f"上传文件失败: {e}")

    create_url = f"{WINROBOT_API_BASE}/api/client/app/develop/create"
    create_body = {
        "Xybot-Client-RequestId": str(uuid.uuid4()),
        "appId": new_app_id,
        "appPackage": {
            "activities": [],
            "appFlowParamList": [],
            "appIcon": app_detail.get("icon", ""),
            "appType": "app",
            "customItems": {
                "gifUrl": None,
                "imageName": extra_info.get("client-custom-item-imageName", ""),
                "imageUrl": extra_info.get("client-custom-item-imageUrl", ""),
                "uiaType": app_detail.get("uiaType", "pc"),
                "videoUrl": extra_info.get("client-custom-item-videoUrl", ""),
            },
            "description": app_detail.get("description", ""),
            "elementLibraryCodes": app_detail.get("elementLibraryCodes", []),
            "enableViewSource": bool(app_detail.get("enableViewSource", 0)),
            "externalDependencies": external_deps,
            "instruction": app_detail.get("instruction", ""),
            "internalDependencies": internal_deps,
            "ipaasDependencies": [],
            "name": app_name,
            "packageCode": "",
            "statistics": {
                "blockCount": extra_info.get("blockCount", 1),
                "flowCount": extra_info.get("flowCount", 1),
                "magicBlockCount": extra_info.get("magicBlockCount", 0),
                "sourceLineCount": extra_info.get("sourceLineCount", 0),
            },
            "uiTags": app_detail.get("uiTags", ""),
            "uiaType": app_detail.get("uiaType", "pc"),
            "videoUrl": app_detail.get("videoUrl", ""),
        },
        "elementLibraryStatus": 0,
        "groupId": None,
        "packageMd5": json_file_md5,
    }

    try:
        create_resp = requests.post(
            create_url, headers=write_headers, json=create_body, verify=_ssl_verify(),
        )
        create_resp.raise_for_status()
        result = create_resp.json()
        if result.get("success"):
            return {"app_id": new_app_id, "app_name": app_name}
        raise WinrobotExternalError(result.get("msg", "创建应用失败"))
    except requests.RequestException as e:
        raise WinrobotExternalError(f"创建应用失败: {e}")


def _call_winrobot_api_with_token_sync(
    token: str, url: str, payload: dict,
) -> dict:
    """使用裸 token 调用影刀 API（无 YDAccount，不自动刷新）"""
    import urllib3
    urllib3.disable_warnings()
    try:
        resp = requests.post(
            url,
            headers=_get_winrobot_headers(token),
            json=payload,
            timeout=30,
            verify=_ssl_verify(),
        )
        if resp.status_code == 200:
            data = resp.json()
            if data.get("code") == 401 or data.get("msg") == "登录过期":
                raise WinrobotAuthError("Token已过期，请确保终端已登录影刀客户端")
            success = data.get("success") or data.get("code") == 200
            if success:
                apps = data.get("data", [])
                page_info = data.get("page", {})
                return {
                    "results": [_format_app(a) for a in apps],
                    "count": page_info.get("total", len(apps)),
                }
            raise WinrobotExternalError(data.get("msg", "影刀API未知错误"))
        raise WinrobotExternalError(f"影刀API请求失败: {resp.status_code}")
    except requests.exceptions.Timeout:
        raise WinrobotExternalError("影刀API请求超时")
    except requests.exceptions.RequestException as e:
        raise WinrobotExternalError(f"调用影刀API失败: {e}")


# ── Async helpers ────────────────────────────────────────────────────────

async def _get_yd_account(session: AsyncSession, yd_account_id: int) -> YDAccount:
    """查找并验证影刀账号"""
    a = await session.get(YDAccount, yd_account_id)
    if not a:
        raise WinrobotBadRequest("影刀账号不存在")
    if not a.access_token:
        if not await run_in_threadpool(_refresh_token_sync, a, session):
            raise WinrobotAuthError("影刀账号未登录或令牌已过期，请重新添加账号")
    return a


async def _call_winrobot_api(
    url: str, yd_account: YDAccount, payload: dict, session: AsyncSession,
) -> dict:
    return await run_in_threadpool(
        _call_winrobot_api_sync, url, yd_account, payload, session,
    )


async def _refresh_token(
    yd_account: YDAccount, session: AsyncSession,
) -> bool:
    return await run_in_threadpool(_refresh_token_sync, yd_account, session)


# ── Service functions ────────────────────────────────────────────────────


async def get_apps(
    session: AsyncSession,
    yd_account_id: int, page: int, size: int, name: str,
) -> dict:
    yd_account = await _get_yd_account(session, yd_account_id)
    return await _call_winrobot_api(
        f"{WINROBOT_API_BASE}/api/client/app/develop/list",
        yd_account,
        {
            "groupId": None, "name": name, "pageType": 1,
            "pageDTO": {"page": page, "size": size}, "sortBy": "4",
        },
        session,
    )


async def get_shared_apps(
    session: AsyncSession,
    yd_account_id: int, page: int, size: int, name: str,
) -> dict:
    yd_account = await _get_yd_account(session, yd_account_id)
    return await _call_winrobot_api(
        f"{WINROBOT_API_BASE}/api/client/app/guest/allAuthority/list",
        yd_account,
        {"name": name, "pageDTO": {"page": page, "size": size}},
        session,
    )


async def get_recycle_apps(
    session: AsyncSession,
    yd_account_id: int, page: int, size: int, name: str,
) -> dict:
    yd_account = await _get_yd_account(session, yd_account_id)
    return await _call_winrobot_api(
        f"{WINROBOT_API_BASE}/api/client/recycle/list",
        yd_account,
        {
            "pageType": 1, "name": name,
            "pageDTO": {"page": page, "size": size},
            "iconResize": 48, "sortBy": "4",
        },
        session,
    )


async def migrate_app(
    session: AsyncSession,
    source_id: int, target_id: int, app_id: str, app_name: str,
) -> dict:
    if not all([source_id, target_id, app_id, app_name]):
        raise WinrobotBadRequest("缺少必要参数")

    source = await _get_yd_account(session, source_id)
    target = await _get_yd_account(session, target_id)

    await _refresh_token(source, session)
    req_id = str(uuid.uuid4())
    sign_data = {"Xybot-Client-RequestId": req_id, "appId": app_id, "env": "online"}
    sign = _generate_sign(sign_data)
    detail_headers = {
        "Xybot-Client-RequestId": req_id,
        "sign": sign,
        "Content-Type": "application/json; charset=utf-8",
        "Authorization": f"bearer {source.access_token}",
        "User-Agent": "RestSharp/107.3.0.0",
    }

    def _fetch_detail():
        detail_resp = requests.post(
            f"{WINROBOT_API_BASE}/api/client/run/appRunningDetail",
            headers=detail_headers,
            data=json.dumps(sign_data, separators=(",", ":")),
            timeout=15, verify=_ssl_verify(),
        )
        detail_resp.raise_for_status()
        return detail_resp.json().get("data", {})

    try:
        app_detail = await run_in_threadpool(_fetch_detail)
    except requests.RequestException as e:
        raise WinrobotExternalError(f"获取应用详情失败: {e}")

    return await run_in_threadpool(
        _import_pipeline_sync, app_detail, target, app_id, app_name, False,
    )


async def import_share_app(
    session: AsyncSession,
    yd_account_id: int, share_url: str, password: str | None, app_name: str | None,
) -> dict:
    if not yd_account_id or not share_url:
        raise WinrobotBadRequest("缺少必要参数(yd_account_id, share_url)")

    yd_account = await _get_yd_account(session, yd_account_id)

    match = re.search(r"inviteKey=(\w+)", share_url)
    if not match:
        raise WinrobotBadRequest("无效的分享链接，无法提取inviteKey")
    invite_key = match.group(1)

    yingdao_headers = {
        "Host": "api.yingdao.com",
        "accept": "*/*",
        "Content-Type": "application/json",
        "referer": "https://www.yingdao.com/",
        "authorization": f"Bearer {yd_account.access_token}",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
    }

    def _acquire():
        detail_resp = requests.get(
            f"{YINGDAO_API_BASE}/api/app/share/noauth/share/appDetail",
            headers=yingdao_headers,
            params={"inviteKey": invite_key}, timeout=15, verify=_ssl_verify(),
        )
        detail_resp.raise_for_status()
        detail_json = detail_resp.json()
        app_id = detail_json.get("data", {}).get("appId")
        if not app_id:
            raise WinrobotExternalError("获取分享应用ID失败")
        resolved_name = app_name or detail_json.get("data", {}).get("appName", "导入应用")

        acquire_body = {"inviteKey": invite_key}
        if password:
            acquire_body["password"] = password
        acquire_resp = requests.post(
            f"{YINGDAO_API_BASE}/api/console/share/acquireByLink",
            headers=yingdao_headers, json=acquire_body, timeout=15, verify=_ssl_verify(),
        )
        acquire_resp.raise_for_status()
        acquire_result = acquire_resp.json()
        if (
            not acquire_result.get("success", True)
            and acquire_result.get("code") != 200
        ):
            raise WinrobotExternalError(acquire_result.get("msg", "领取分享应用失败"))
        return app_id, resolved_name

    try:
        app_id, resolved_name = await run_in_threadpool(_acquire)
    except requests.RequestException as e:
        raise WinrobotExternalError(f"获取分享应用详情失败: {e}")

    return await run_in_threadpool(
        _import_pipeline_sync, None, yd_account, app_id, resolved_name, True,
    )


async def get_apps_with_token(
    token: str, page: int, size: int, name: str,
) -> dict:
    """使用客户端提供的 token 获取影刀应用列表（用于远程下发）"""
    return await run_in_threadpool(
        _call_winrobot_api_with_token_sync,
        token,
        f"{WINROBOT_API_BASE}/api/client/app/develop/list",
        {
            "groupId": None, "name": name, "pageType": 1,
            "pageDTO": {"page": page, "size": size}, "sortBy": "4",
        },
    )


async def upload_app(
    session: AsyncSession,
    yd_account_id: int,
    file: UploadFile,
    app_name: str = "",
) -> dict:
    if not file:
        raise WinrobotBadRequest("缺少应用文件")

    yd_account = await _get_yd_account(session, yd_account_id)

    file_content = await file.read()

    try:
        with zipfile.ZipFile(io.BytesIO(file_content), "r") as zf:
            json_content = None
            for item in zf.namelist():
                if item.endswith(".json") and "package" in item.lower():
                    json_content = zf.read(item)
                    break
        if not json_content:
            raise WinrobotBadRequest("未找到 package.json 文件")

        json_data = json.loads(json_content)
        new_app_id = str(uuid.uuid4())
        old_uuid = json_data.get("uuid", "")
        json_data["uuid"] = new_app_id
        json_content = json.dumps(json_data, ensure_ascii=False).encode("utf-8")

        output_buffer = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(file_content), "r") as zip_in:
            with zipfile.ZipFile(output_buffer, "w", zipfile.ZIP_DEFLATED) as zip_out:
                for item in zip_in.namelist():
                    fdata = zip_in.read(item)
                    if item.endswith("package.json"):
                        pkg = json.loads(fdata)
                        if pkg.get("uuid") == old_uuid:
                            pkg["uuid"] = new_app_id
                            fdata = json.dumps(
                                pkg, ensure_ascii=False,
                            ).encode("utf-8")
                    zip_out.writestr(item, fdata)
        bot_content = output_buffer.getvalue()

        if not app_name:
            app_name = json_data.get("name", "未命名应用")
        extra_info = json.loads(json_data.get("extraInfo", "{}"))
    except zipfile.BadZipFile:
        raise WinrobotBadRequest("无效的压缩包文件")
    except json.JSONDecodeError as e:
        raise WinrobotBadRequest(f"解析 package.json 失败: {e}")

    assign_url = f"{WINROBOT_API_BASE}/api/client/app/file/assignUploadUrl"
    headers = _get_winrobot_headers(yd_account.access_token)

    def _upload_and_create():
        bot_assign = requests.post(
            assign_url, headers=headers,
            json={"appId": new_app_id, "appType": "app", "version": "", "isBot": True},
            verify=_ssl_verify(),
        )
        bot_assign.raise_for_status()
        bot_upload_url = bot_assign.json().get("data", {}).get("uploadUrl")
        encoded = base64.b64encode(bot_content).decode("utf-8")
        requests.put(bot_upload_url, data=base64.b64decode(encoded), verify=_ssl_verify())

        json_assign = requests.post(
            assign_url, headers=headers,
            json={"appId": new_app_id, "appType": "app", "version": "", "isBot": False},
            verify=_ssl_verify(),
        )
        json_assign.raise_for_status()
        json_upload_data = json_assign.json().get("data", {})
        json_upload_url = json_upload_data.get("uploadUrl")
        json_file_md5 = json_upload_data.get("fileKeyMd5")
        requests.put(
            json_upload_url, data=json_content,
            headers={"Content-Type": "application/json; charset=utf-8"},
            verify=_ssl_verify(),
        )

        create_url = f"{WINROBOT_API_BASE}/api/client/app/develop/create"
        create_body = {
            "Xybot-Client-RequestId": str(uuid.uuid4()),
            "appId": new_app_id,
            "appPackage": {
                "activities": [],
                "appFlowParamList": [],
                "appIcon": json_data.get("icon", ""),
                "appType": "app",
                "customItems": {
                    "gifUrl": None,
                    "imageName": extra_info.get("client-custom-item-imageName", ""),
                    "imageUrl": extra_info.get("client-custom-item-imageUrl", ""),
                    "uiaType": json_data.get("uiaType", "pc"),
                    "videoUrl": extra_info.get("client-custom-item-videoUrl", ""),
                },
                "description": json_data.get("description", ""),
                "elementLibraryCodes": [],
                "enableViewSource": False,
                "externalDependencies": json_data.get("external_dependencies", {}),
                "instruction": "",
                "internalDependencies": json_data.get("internaldependencies", {}),
                "ipaasDependencies": [],
                "name": app_name,
                "packageCode": "",
                "statistics": {
                    "blockCount": extra_info.get("blockCount", 1),
                    "flowCount": extra_info.get("flowCount", 1),
                    "magicBlockCount": extra_info.get("magicBlockCount", 0),
                    "sourceLineCount": extra_info.get("sourceLineCount", 0),
                },
                "uiTags": "",
                "uiaType": json_data.get("uiaType", "pc"),
                "videoUrl": json_data.get("videoUrl", ""),
            },
            "elementLibraryStatus": 0,
            "groupId": None,
            "packageMd5": json_file_md5,
        }
        create_resp = requests.post(
            create_url, headers=headers, json=create_body, verify=_ssl_verify(),
        )
        create_resp.raise_for_status()
        result = create_resp.json()
        if result.get("success"):
            return {"app_id": new_app_id, "app_name": app_name}
        raise WinrobotExternalError(result.get("msg", "创建应用失败"))

    try:
        return await run_in_threadpool(_upload_and_create)
    except requests.RequestException as e:
        raise WinrobotExternalError(f"上传/创建失败: {e}")
