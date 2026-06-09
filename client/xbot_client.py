"""
Xbot_bot 远程控制客户端
"""
import os
import sys
import json
import struct
import re
import base64
import logging
import winreg
import subprocess
import time
import threading
from contextlib import suppress
from typing import Any
from logging.handlers import RotatingFileHandler
from urllib.parse import urlencode
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QTextEdit, QFrame
)
from PySide6.QtCore import Qt, QThread, Signal, QSharedMemory
import websocket
from PySide6.QtCore import QByteArray, QBuffer, QIODevice
from PySide6.QtGui import QGuiApplication


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(BASE_DIR, "xbot_client.log")
PENDING_MESSAGES_FILE = os.path.join(BASE_DIR, ".pending_messages.jsonl")

logger = logging.getLogger("xbot_client")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=1_048_576,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)


def debug_log(message: str, level: int = logging.INFO):
    """统一调试日志输出入口。"""
    logger.log(level, message)


MAX_UI_LOG_LINES = 1000
RELIABLE_MESSAGE_TYPES = {"CMD_RESULT", "LOG_SYNC"}
MAX_PENDING_MESSAGES = 1000
PENDING_MESSAGES_LOCK = threading.Lock()
SHADOWBOT_WAIT_TIMEOUT_ENV = "SHADOWBOT_TASK_WAIT_TIMEOUT_SECONDS"
DEFAULT_SHADOWBOT_WAIT_TIMEOUT_SECONDS = 1800
WS_HEARTBEAT_INTERVAL_SECONDS = 20
WS_HEARTBEAT_TIMEOUT_SECONDS = 55
WS_REGISTER_TIMEOUT_SECONDS = 20
WS_RECONNECT_DELAY_SECONDS = 3
PREVIEW_SCREENSHOT_JPEG_QUALITY = 25
PREVIEW_SCREENSHOT_MAX_WIDTH = 480


def get_shadowbot_wait_timeout_seconds() -> int | None:
    raw_value = os.environ.get(SHADOWBOT_WAIT_TIMEOUT_ENV, "").strip()
    if not raw_value:
        return DEFAULT_SHADOWBOT_WAIT_TIMEOUT_SECONDS
    try:
        timeout_seconds = int(raw_value)
    except ValueError:
        debug_log(
            f"[shadowbot] invalid {SHADOWBOT_WAIT_TIMEOUT_ENV}={raw_value!r}, using default timeout",
            logging.WARNING,
        )
        return DEFAULT_SHADOWBOT_WAIT_TIMEOUT_SECONDS
    return timeout_seconds if timeout_seconds > 0 else DEFAULT_SHADOWBOT_WAIT_TIMEOUT_SECONDS


def extract_shadowbot_token():
    """从 ShadowBot 日志中提取最新的 OAuth token"""
    log_dir = os.path.join(os.environ.get("LOCALAPPDATA", ""), "ShadowBot", "log")
    if not os.path.isdir(log_dir):
        return None

    log_pattern = re.compile(r"^\d+\.log$")
    latest_file = None
    latest_time = None
    for filename in os.listdir(log_dir):
        if log_pattern.match(filename):
            filepath = os.path.join(log_dir, filename)
            mtime = os.path.getmtime(filepath)
            if latest_time is None or mtime > latest_time:
                latest_file = filepath
                latest_time = mtime

    if not latest_file:
        return None

    token_pattern = re.compile(r"start Token Refresh: current token:\[(\w+-\w+-\w+-\w+-\w+)\]")
    tokens = []
    with open(latest_file, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            match = token_pattern.search(line)
            if match:
                tokens.append(match.group(1))

    return tokens[-1] if tokens else None


def parse_shadowbot_icon_path(value):
    if not value:
        return None
    value = value.strip('"')
    if ',' in value:
        value = value.rsplit(',', 1)[0]
    if os.path.exists(value):
        return value
    return None


def resolve_shadowbot_candidate(value: str | None):
    if not value or not isinstance(value, str):
        return None
    value = value.strip('"')
    if "ShadowBot.exe" in value:
        return value
    if "shadowbot" in value.lower() and value.endswith(".exe"):
        return value
    if os.path.isdir(value):
        exe = os.path.join(value, "ShadowBot.exe")
        if os.path.exists(exe):
            return exe
    return None


def try_shadowbot_default_icon_paths():
    for hkey, subkey in [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Classes\ShadowBot\DefaultIcon"),
        (winreg.HKEY_CLASSES_ROOT, r"ShadowBot\DefaultIcon"),
    ]:
        try:
            with winreg.OpenKey(hkey, subkey) as key:
                value, _ = winreg.QueryValueEx(key, "")
                result = parse_shadowbot_icon_path(value)
                if result:
                    return result
        except Exception as e:
            debug_log(f"[shadowbot] registry lookup failed: {subkey}: {e}", logging.DEBUG)
    return None


def try_shadowbot_registry_keys():
    keys = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\ShadowBot"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\ShadowBot"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\ShadowBot"),
    ]

    for hkey, subkey in keys:
        try:
            with winreg.OpenKey(hkey, subkey) as key:
                i = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(key, i)
                        i += 1
                        result = resolve_shadowbot_candidate(value if name else None)
                        if result:
                            return result
                    except OSError:
                        break
        except OSError as e:
            debug_log(f"[shadowbot] registry scan failed: {subkey}: {e}", logging.DEBUG)
    return None


def try_shadowbot_uninstall_keys():
    uninstall_guids = [
        r"{CD0C508E-D6A7-48D3-93D7-269FA68A1440}_is1",
    ]

    for hkey in [winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER]:
        for guid in uninstall_guids:
            try:
                subkey = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{guid}"
                with winreg.OpenKey(hkey, subkey) as key:
                    display_name, _ = winreg.QueryValueEx(key, "DisplayName")
                    if display_name and "ShadowBot" in str(display_name):
                        install_location, _ = winreg.QueryValueEx(key, "InstallLocation")
                        result = resolve_shadowbot_candidate(install_location)
                        if result:
                            return result
            except Exception as e:
                debug_log(f"[shadowbot] uninstall guid lookup failed: {guid}: {e}", logging.DEBUG)

        try:
            uninstall_key = winreg.OpenKey(hkey, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")
            for i in range(winreg.QueryInfoKey(uninstall_key)[0]):
                try:
                    name = winreg.EnumKey(uninstall_key, i)
                    full_path = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{name}"
                    with winreg.OpenKey(hkey, full_path) as key:
                        display_name, _ = winreg.QueryValueEx(key, "DisplayName")
                        if not display_name or "ShadowBot" not in str(display_name):
                            continue
                        for val_name in ["InstallLocation", "InstallPath", "Path", "Executable"]:
                            try:
                                val, _ = winreg.QueryValueEx(key, val_name)
                                result = resolve_shadowbot_candidate(val)
                                if result:
                                    return result
                            except Exception as e:
                                debug_log(f"[shadowbot] alternate install value lookup failed: {val_name}: {e}", logging.DEBUG)
                except Exception as e:
                    debug_log(f"[shadowbot] uninstall item parse failed: {name}: {e}", logging.DEBUG)
        except Exception as e:
            debug_log(f"[shadowbot] uninstall registry traversal failed: {e}", logging.DEBUG)
    return None


def try_shadowbot_guess_paths():
    guess_paths = [
        r"C:\Program Files\ShadowBot\ShadowBot.exe",
        r"C:\Program Files (x86)\ShadowBot\ShadowBot.exe",
        r"D:\Program Files\ShadowBot\ShadowBot.exe",
        r"D:\Program Files (x86)\ShadowBot\ShadowBot.exe",
    ]
    for guess in guess_paths:
        if os.path.exists(guess):
            return guess
    return None


def find_shadowbot_path():
    """从注册表查找 ShadowBot.exe 安装路径"""
    for resolver in (
        try_shadowbot_default_icon_paths,
        try_shadowbot_registry_keys,
        try_shadowbot_uninstall_keys,
        try_shadowbot_guess_paths,
    ):
        result = resolver()
        if result:
            return result
    return None


def extract_shadowbot_args(cmd: str) -> str:
    return cmd.split("?", 1)[1] if "?" in cmd else ""


def build_shadowbot_uri(params: dict[str, Any]) -> tuple[str, str]:
    """Build a ShadowBot Run URI with URL-encoded query params."""
    query = urlencode([(str(key), str(value)) for key, value in params.items()])
    return f"shadowbot:Run?{query}", query


def build_command_result(kind: str, success: bool, output: str, pid: int | None = None, shadowbot_args: str = "") -> dict:
    return {
        "kind": kind,
        "success": success,
        "pid": pid,
        "shadowbot_args": shadowbot_args,
        "output": output,
    }


def is_reliable_message(data: dict) -> bool:
    return data.get("type") in RELIABLE_MESSAGE_TYPES


def load_pending_messages() -> list[dict]:
    with PENDING_MESSAGES_LOCK:
        return _load_pending_messages_unlocked()


def write_pending_messages(messages: list[dict]):
    with PENDING_MESSAGES_LOCK:
        _write_pending_messages_unlocked(messages)


def _load_pending_messages_unlocked() -> list[dict]:
    if not os.path.exists(PENDING_MESSAGES_FILE):
        return []
    messages = []
    try:
        with open(PENDING_MESSAGES_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                    if isinstance(item, dict):
                        messages.append(item)
                except json.JSONDecodeError:
                    continue
    except Exception as e:
        debug_log(f"[pending] load failed: {e}", logging.WARNING)
    return messages[-MAX_PENDING_MESSAGES:]


def _write_pending_messages_unlocked(messages: list[dict]):
    try:
        if not messages:
            if os.path.exists(PENDING_MESSAGES_FILE):
                os.remove(PENDING_MESSAGES_FILE)
            return
        with open(PENDING_MESSAGES_FILE, "w", encoding="utf-8") as f:
            for item in messages[-MAX_PENDING_MESSAGES:]:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
    except Exception as e:
        debug_log(f"[pending] write failed: {e}", logging.WARNING)


def enqueue_pending_message(data: dict):
    if not is_reliable_message(data):
        return
    with PENDING_MESSAGES_LOCK:
        messages = _load_pending_messages_unlocked()
        messages.append({
            "createdAt": time.time(),
            "data": data,
        })
        _write_pending_messages_unlocked(messages)
    debug_log(f"[pending] queued reliable message type={data.get('type')}")


def send_ctrl_alt_q():
    """发送 Ctrl+Alt+Q 热键。"""
    import ctypes

    vk_control = 0x11
    vk_menu = 0x12
    vk_q = 0x51
    keyeventf_keyup = 0x0002

    user32 = ctypes.windll.user32
    user32.keybd_event(vk_control, 0, 0, 0)
    user32.keybd_event(vk_menu, 0, 0, 0)
    user32.keybd_event(vk_q, 0, 0, 0)
    user32.keybd_event(vk_q, 0, keyeventf_keyup, 0)
    user32.keybd_event(vk_menu, 0, keyeventf_keyup, 0)
    user32.keybd_event(vk_control, 0, keyeventf_keyup, 0)


def send_mouse_click(x: int, y: int, button: str = "left"):
    """Move the cursor to a screen coordinate and send a mouse click."""
    import ctypes

    button_flags = {
        "left": (0x0002, 0x0004),
        "right": (0x0008, 0x0010),
        "middle": (0x0020, 0x0040),
    }
    down_flag, up_flag = button_flags.get(button, button_flags["left"])
    user32 = ctypes.windll.user32
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.03)
    user32.mouse_event(down_flag, 0, 0, 0, 0)
    time.sleep(0.03)
    user32.mouse_event(up_flag, 0, 0, 0, 0)


def send_keyboard_text(text: str, press_enter: bool = True):
    """Type Unicode text into the active window and optionally press Enter."""
    import ctypes
    from ctypes import wintypes

    if not isinstance(text, str):
        text = str(text)
    if not text and not press_enter:
        return

    user32 = ctypes.windll.user32
    input_keyboard = 1
    keyeventf_keyup = 0x0002
    keyeventf_unicode = 0x0004
    vk_return = 0x0D
    ulong_ptr = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ulong_ptr),
        ]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ulong_ptr),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        ]

    class INPUT_UNION(ctypes.Union):
        _fields_ = [
            ("mi", MOUSEINPUT),
            ("ki", KEYBDINPUT),
            ("hi", HARDWAREINPUT),
        ]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", INPUT_UNION)]

    def make_key_input(vk: int, scan: int, flags: int) -> INPUT:
        item = INPUT()
        item.type = input_keyboard
        item.u.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
        return item

    inputs = []
    encoded_text = text.encode("utf-16-le")
    utf16_units = [
        int.from_bytes(encoded_text[index:index + 2], "little")
        for index in range(0, len(encoded_text), 2)
    ]
    for unit in utf16_units:
        inputs.append(make_key_input(0, unit, keyeventf_unicode))
        inputs.append(make_key_input(0, unit, keyeventf_unicode | keyeventf_keyup))
    if press_enter:
        inputs.append(make_key_input(vk_return, 0, 0))
        inputs.append(make_key_input(vk_return, 0, keyeventf_keyup))

    if not inputs:
        return
    input_array = (INPUT * len(inputs))(*inputs)
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT
    sent = user32.SendInput(len(inputs), input_array, ctypes.sizeof(INPUT))
    if sent != len(inputs):
        raise ctypes.WinError()


def send_keyboard_keys(sequence: list[tuple[int, bool]]):
    """Send virtual-key down/up events to the active window."""
    import ctypes
    from ctypes import wintypes

    if not sequence:
        return

    user32 = ctypes.windll.user32
    input_keyboard = 1
    keyeventf_keyup = 0x0002
    ulong_ptr = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ulong_ptr),
        ]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ulong_ptr),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        ]

    class INPUT_UNION(ctypes.Union):
        _fields_ = [
            ("mi", MOUSEINPUT),
            ("ki", KEYBDINPUT),
            ("hi", HARDWAREINPUT),
        ]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", INPUT_UNION)]

    inputs = []
    for vk, is_key_up in sequence:
        item = INPUT()
        item.type = input_keyboard
        item.u.ki = KEYBDINPUT(int(vk), 0, keyeventf_keyup if is_key_up else 0, 0, 0)
        inputs.append(item)

    input_array = (INPUT * len(inputs))(*inputs)
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT
    sent = user32.SendInput(len(inputs), input_array, ctypes.sizeof(INPUT))
    if sent != len(inputs):
        raise ctypes.WinError()


def send_keyboard_backspace(count: int = 1):
    count = max(1, min(int(count), 100))
    vk_back = 0x08
    sequence = []
    for _ in range(count):
        sequence.append((vk_back, False))
        sequence.append((vk_back, True))
    send_keyboard_keys(sequence)


def send_keyboard_select_all_delete():
    vk_control = 0x11
    vk_a = 0x41
    sequence = [
        (vk_control, False),
        (vk_a, False),
        (vk_a, True),
        (vk_control, True),
    ]
    send_keyboard_keys(sequence)
    time.sleep(0.03)
    send_keyboard_backspace(1)


def run_command(cmd):
    """执行命令并返回结构化结果（不含 ShadowBot 任务等待）"""
    debug_log(f"[DEBUG run_command ENTRY] cmd={cmd!r}")

    if "shadowbot:run" in cmd.lower():
        shadowbot_path = find_shadowbot_path()
        debug_log(f"[DEBUG] shadowbot_path={shadowbot_path!r}")

        if shadowbot_path:
            try:
                shadowbot_args = extract_shadowbot_args(cmd)

                shadowbot_uri = f"shadowbot:Run?{shadowbot_args}"
                debug_log(f"[DEBUG] executing ShadowBot: {shadowbot_path!r} {shadowbot_uri!r}")
                proc = subprocess.Popen(
                    [shadowbot_path, shadowbot_uri],
                    shell=False,
                )

                return build_command_result(
                    kind="shadowbot",
                    success=True,
                    pid=proc.pid,
                    shadowbot_args=shadowbot_args,
                    output=f"ShadowBot launched (pid={proc.pid})",
                )
                
            except Exception as e:
                return build_command_result(
                    kind="shadowbot",
                    success=False,
                    pid=None,
                    shadowbot_args="",
                    output=f"Error launching ShadowBot via exe: {e}",
                )
        else:
            # 注册表找不到，退回用 URL scheme
            try:
                shadowbot_args = extract_shadowbot_args(cmd)
                shadowbot_uri = f"shadowbot:Run?{shadowbot_args}"
                debug_log(f"[DEBUG] trying os.startfile({shadowbot_uri!r})")
                os.startfile(shadowbot_uri)
                return build_command_result(
                    kind="shadowbot",
                    success=False,
                    pid=None,
                    shadowbot_args=shadowbot_args,
                    output=(
                        f"Launched via URL scheme: {shadowbot_uri}. "
                        "Task completion tracking is unavailable without a ShadowBot executable path."
                    ),
                )
            except Exception as e:
                return build_command_result(
                    kind="shadowbot",
                    success=False,
                    pid=None,
                    shadowbot_args="",
                    output=f"Error: ShadowBot not found, URL scheme failed: {e}",
                )

    try:
        use_shell = sys.platform == "win32"
        result = subprocess.run(
            cmd,
            shell=use_shell,
            capture_output=True,
            text=True,
            timeout=30
        )
        output = result.stderr or result.stdout
        output = output.strip() if output.strip() else "(no output)"
        return build_command_result(
            kind="command",
            success=result.returncode == 0,
            output=output,
        )
    except subprocess.TimeoutExpired:
        return build_command_result(
            kind="command",
            success=False,
            output="Command timed out",
        )
    except Exception as e:
        return build_command_result(
            kind="command",
            success=False,
            output=f"Error: {str(e)}",
        )


def extract_robot_uuid(shadowbot_args):
    """从参数中提取 robot-uuid"""
    for arg in shadowbot_args.split("&"):
        if arg.startswith("robot-uuid="):
            return arg.split("=", 1)[1]
    return None


# ──────────────────────────────────────────────────────
#  颜色常量
# ──────────────────────────────────────────────────────
C_BG        = "#F5F5F4"
C_SIDEBAR   = "#1C1C1C"
C_SIDEBAR_H = "#2C2C2C"
C_ACTIVE    = "#E8E8E8"
C_TEXT_M    = "#A0A0A0"
C_TEXT_S    = "#606060"
C_BORDER    = "#E0E0E0"
C_GREEN     = "#16A34A"
C_RED       = "#DC2626"
C_BLUE      = "#2563EB"


class WebSocketThread(QThread):
    message_received = Signal(str)
    connected    = Signal()
    disconnected = Signal()
    error        = Signal(str)
    retrying     = Signal(int)

    def __init__(self, url, token=None, client_name=None):
        super().__init__()
        self.url   = url
        self.token = token
        self.ws    = None
        self._running = True
        self._retry_count = 0
        self._heartbeat_timer = None
        self._heartbeat_generation = 0
        self._should_reconnect = True
        self._registered = False
        self._opened_at = 0.0
        self._last_heartbeat_sent_at = 0.0
        self._waiting_heartbeat_ack = False
        self._sb_generation = 0
        self._send_lock = threading.Lock()
        # 从配置文件加载客户端ID
        self.client_id = load_client_id()
        self.hostname = os.environ.get("COMPUTERNAME", os.environ.get("HOSTNAME", "unknown"))
        self.client_name = client_name or self.hostname  # 自定义名称，默认为 hostname

    def _socket_connected(self) -> bool:
        return bool(self.ws and self.ws.sock and self.ws.sock.connected)

    def _send_json(self, data: dict) -> bool:
        if not self._socket_connected():
            return False
        try:
            encoded = json.dumps(data, ensure_ascii=False)
            with self._send_lock:
                if not self._socket_connected():
                    return False
                self.ws.send(encoded)
            return True
        except Exception as e:
            debug_log(f"[ws] send failed: {e}", logging.WARNING)
            return False

    def _close_for_reconnect(self, reason: str):
        if not self._running:
            return
        debug_log(f"[ws] {reason}; closing socket to reconnect", logging.WARNING)
        try:
            if self.ws:
                self.ws.close()
        except Exception as e:
            debug_log(f"[ws] close for reconnect failed: {e}", logging.DEBUG)

    def _start_heartbeat(self):
        """启动心跳与注册超时 watchdog。"""
        self._heartbeat_generation += 1
        generation = self._heartbeat_generation

        def heartbeat_loop():
            next_heartbeat_at = time.monotonic() + WS_HEARTBEAT_INTERVAL_SECONDS
            while self._running and generation == self._heartbeat_generation:
                try:
                    time.sleep(1)
                    if generation != self._heartbeat_generation:
                        break
                    if not self._socket_connected():
                        continue

                    now = time.monotonic()
                    if not self._registered:
                        if self._opened_at and now - self._opened_at > WS_REGISTER_TIMEOUT_SECONDS:
                            self._close_for_reconnect("registration timeout")
                            break
                        continue

                    if (
                        self._waiting_heartbeat_ack
                        and self._last_heartbeat_sent_at
                        and now - self._last_heartbeat_sent_at > WS_HEARTBEAT_TIMEOUT_SECONDS
                    ):
                        self._close_for_reconnect("heartbeat ack timeout")
                        break

                    if now >= next_heartbeat_at:
                        sent = self.send({
                            "type": "HEARTBEAT",
                            "clientId": self.client_id,
                            "payload": {},
                        })
                        if not sent:
                            self._close_for_reconnect("heartbeat send failed")
                            break
                        self._last_heartbeat_sent_at = now
                        self._waiting_heartbeat_ack = True
                        next_heartbeat_at = now + WS_HEARTBEAT_INTERVAL_SECONDS
                except Exception as e:
                    debug_log(f"[ws] heartbeat watchdog stopped: {e}", logging.WARNING)
                    break
        self._heartbeat_timer = threading.Thread(target=heartbeat_loop, daemon=True)
        self._heartbeat_timer.start()

    def _start_shadowbot_log_monitor(self):
        self._sb_generation += 1
        generation = self._sb_generation
        from datetime import datetime
        log_dir = os.path.join(os.environ.get("LOCALAPPDATA", ""), "ShadowBot", "log")

        def get_log_path():
            today = datetime.now().strftime("%Y%m%d")
            return os.path.join(log_dir, f"{today}.log")

        self._sb_log_pos = 0
        self._tl_read_positions = {}  # tasklog 文件读取位置
        self._suppress_monitor_sync = False  # ShadowBotWaitThread 活跃时暂停 monitor 的 tasklog 同步

        def sync_tasklogs():
            try:
                active_updates = []
                now = time.time()
                for tasklog_file, records in read_new_tasklog_records(self._tl_read_positions):
                    if now - os.path.getmtime(tasklog_file) > 30:
                        continue
                    active_updates.append((tasklog_file, records))

                if active_updates:
                    debug_log(f"[sb monitor] {len(active_updates)} active tasklog files")

                for tasklog_file, records in active_updates:
                    log_texts = format_tasklog_sync_lines(records)
                    debug_log(f"[sb monitor] sync {len(log_texts)} lines from {os.path.basename(tasklog_file)}")
                    self.send({
                        "type": "LOG_SYNC",
                        "logs": log_texts
                    })
            except Exception as e:
                debug_log(f"[sb monitor] tasklog sync error: {e}")

        def monitor_loop():
            debug_log("[sb monitor] loop started")
            while self._running and generation == self._sb_generation:
                try:
                    time.sleep(5)

                    log_path = get_log_path()
                    if os.path.exists(log_path):
                        size = os.path.getsize(log_path)
                        if size > self._sb_log_pos:
                            with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
                                f.seek(self._sb_log_pos)
                                new_text = f.read()
                            self._sb_log_pos = size
                            new_lower = new_text.lower()
                            started = any(keyword in new_lower for keyword in TASK_START_KEYWORDS)
                            ended = any(keyword in new_lower for keyword in TASK_END_KEYWORDS)

                            if started and not self._reported_running:
                                debug_log("[sb monitor] task started detected")
                                self._reported_running = True
                                self._reported_idle = False
                                # 新任务开始时，以当前文件大小为基线，只读取后续新增日志
                                self._tl_read_positions = snapshot_tasklog_positions()
                                self.send({
                                    "type": "ENGINE_STATUS",
                                    "clientId": self.client_id,
                                    "payload": {"status": "running"},
                                })

                            if ended and self._reported_running:
                                debug_log("[sb monitor] task ended detected")
                                self._reported_running = False
                                self._reported_idle = True
                                self.send({
                                    "type": "ENGINE_STATUS",
                                    "clientId": self.client_id,
                                    "payload": {"status": "idle"},
                                })

                    # 任务运行中时同步 tasklog（ShadowBotWaitThread 活跃时跳过，避免重复推送）
                    if self._reported_running and not self._suppress_monitor_sync:
                        sync_tasklogs()

                except Exception as e:
                    debug_log(f"[sb monitor] error: {e}")

        self._reported_running = False
        self._reported_idle = True
        debug_log("[sb monitor] starting shadowbot log monitor")
        self._sb_timer = threading.Thread(target=monitor_loop, daemon=True)
        self._sb_timer.start()

    def run(self):
        while self._running:
            try:
                self.ws = websocket.WebSocketApp(
                    self.url,
                    on_open=self._on_open,
                    on_message=self._on_message,
                    on_error=self._on_error,
                    on_close=self._on_close,
                )
                self.ws.run_forever(ping_interval=20, ping_timeout=8)
            except Exception as e:
                if not self._running:
                    break
                self.error.emit(str(e))
            if not self._running or not self._should_reconnect:
                break
            self._retry_count += 1
            self.retrying.emit(self._retry_count)
            time.sleep(WS_RECONNECT_DELAY_SECONDS)

    def _on_open(self, ws):
        self._retry_count = 0
        self._should_reconnect = True
        self._registered = False
        self._opened_at = time.monotonic()
        self._last_heartbeat_sent_at = 0.0
        self._waiting_heartbeat_ack = False
        # 注册为终端（rebuild 协议：所有字段在顶层）
        register_msg = {
            "type": "REGISTER",
            "clientId": self.client_id,
            "clientName": self.client_name,
            "hostname": self.hostname,
            "os": sys.platform,
            "version": "1.0.0",
        }
        if self.token:
            register_msg["token"] = self.token
        self._send_json(register_msg)
        # 启动注册超时与心跳 watchdog；真正 connected 等 REGISTERED。
        self._start_heartbeat()

    def _on_message(self, ws, msg):
        try:
            data = json.loads(msg)
            if data.get("type") == "REGISTERED":
                self._registered = True
                self._waiting_heartbeat_ack = False
                self._last_heartbeat_sent_at = 0.0
                self.connected.emit()
                self._flush_pending_messages()
                self._start_shadowbot_log_monitor()
            elif data.get("type") == "HEARTBEAT_ACK":
                self._waiting_heartbeat_ack = False
            elif data.get("type") == "ERROR" and not self._registered:
                message = str(data.get("message", "注册失败"))
                self.error.emit(message)
                self._should_reconnect = False
                self._running = False
                with suppress(Exception):
                    ws.close()
        except Exception as e:
            debug_log(f"[ws] message pre-handle failed: {e}", logging.DEBUG)
        self.message_received.emit(msg)

    def send(self, data):
        reliable = is_reliable_message(data)
        if reliable and not self._registered:
            enqueue_pending_message(data)
            return False

        if reliable and load_pending_messages():
            enqueue_pending_message(data)
            self._flush_pending_messages()
            return True

        if self._send_json(data):
            return True
        enqueue_pending_message(data)
        return False

    def _flush_pending_messages(self):
        if not self._registered:
            return
        if not self.ws or not self.ws.sock or not self.ws.sock.connected:
            return

        flushed = 0
        with PENDING_MESSAGES_LOCK:
            pending = _load_pending_messages_unlocked()
            if not pending:
                return

            remaining = []
            for index, item in enumerate(pending):
                data = item.get("data")
                if not isinstance(data, dict):
                    continue
                if self._send_json(data):
                    flushed += 1
                    continue
                remaining.append(item)
                remaining.extend(pending[index + 1:])
                break
            _write_pending_messages_unlocked(remaining)
        if flushed:
            debug_log(f"[pending] flushed {flushed} reliable messages")

    def _on_error(self, ws, error):
        err_str = str(error)
        self.error.emit(err_str)
    
    def _on_close(self, ws, close_status_code, close_msg):
        self._heartbeat_generation += 1
        self._sb_generation += 1
        self.ws = None
        self._registered = False
        self._opened_at = 0.0
        self._last_heartbeat_sent_at = 0.0
        self._waiting_heartbeat_ack = False
        if close_status_code in {4000, 4001, 4009}:
            self._should_reconnect = False
            self._running = False
        self.disconnected.emit()

    def stop(self):
        self._running = False
        self._should_reconnect = False
        self._heartbeat_generation += 1
        self._sb_generation += 1
        if self.ws:
            self.ws.close()


# ──────────────────────────────────────────────────────
#  .tasklog 二进制文件解析
# ──────────────────────────────────────────────────────
TASKLOG_HEADER_SIZE = 13
TASKLOG_RECORD_TYPES = {0x01, 0x02, 0x03, 0x04}
TASKLOG_LEVEL_LABELS = {
    0x01: "DEBUG",
    0x02: "INFO",
    0x03: "WARN",
    0x04: "ERROR",
}
TASK_START_KEYWORDS = ("task continue", "new task", "robot task test started")
TASK_END_KEYWORDS = ("task end", "robot task test closed", "xbot engine exited")


def parse_tasklog_data(data: bytes) -> list:
    records = []
    offset = 0
    while offset + TASKLOG_HEADER_SIZE <= len(data):
        record_type = data[offset]
        if record_type not in TASKLOG_RECORD_TYPES:
            offset += 1
            continue
        header1 = struct.unpack_from('<I', data, offset + 1)[0]
        header2 = struct.unpack_from('<I', data, offset + 5)[0]
        data_len = struct.unpack_from('<I', data, offset + 9)[0]
        offset += TASKLOG_HEADER_SIZE
        if offset + data_len > len(data):
            break
        text = data[offset:offset + data_len]
        try:
            text_str = text.decode('utf-8')
        except UnicodeDecodeError:
            text_str = text.decode('utf-8', errors='replace')
        records.append({
            'index': len(records),
            'type': record_type,
            'level': TASKLOG_LEVEL_LABELS.get(record_type, "INFO"),
            'header1': header1,
            'header2': header2,
            'text': text_str,
        })
        offset += data_len
    return records


def find_tasklog_files():
    """查找所有 .tasklog 文件"""
    files = []
    local_app_data = os.environ.get('LOCALAPPDATA', '')
    base_dirs = [
        os.path.join(local_app_data, 'ShadowBot', 'task_logs'),
        os.path.join(local_app_data, 'ShadowBot', 'users'),
    ]
    for base_dir in base_dirs:
        if not os.path.isdir(base_dir):
            continue
        # 直接扫描 task_logs 目录
        if base_dir.endswith('task_logs'):
            for f in os.listdir(base_dir):
                if f.endswith('.tasklog'):
                    files.append(os.path.join(base_dir, f))
        else:
            # 扫描 users/*/task_logs
            for uid in os.listdir(base_dir):
                log_dir = os.path.join(base_dir, uid, 'task_logs')
                if os.path.isdir(log_dir):
                    for f in os.listdir(log_dir):
                        if f.endswith('.tasklog'):
                            files.append(os.path.join(log_dir, f))
    return sorted(set(files))


def read_new_tasklog_records(read_positions: dict[str, int]) -> list[tuple[str, list[dict]]]:
    updates = []
    for tasklog_file in find_tasklog_files():
        try:
            size = os.path.getsize(tasklog_file)
            last_pos = read_positions.get(tasklog_file, 0)
            if size <= last_pos:
                continue
            with open(tasklog_file, 'rb') as f:
                f.seek(last_pos)
                records = parse_tasklog_data(f.read())
            read_positions[tasklog_file] = size
            if records:
                updates.append((tasklog_file, records))
        except Exception as e:
            debug_log(f"[shadowbot] tasklog read failed: {tasklog_file}: {e}", logging.DEBUG)
    return updates


def snapshot_tasklog_positions() -> dict[str, int]:
    positions = {}
    for tasklog_file in find_tasklog_files():
        try:
            positions[tasklog_file] = os.path.getsize(tasklog_file)
        except Exception as e:
            debug_log(f"[shadowbot] tasklog stat failed: {tasklog_file}: {e}", logging.DEBUG)
    return positions


def format_tasklog_sync_lines(records: list[dict]) -> list[str]:
    from datetime import datetime

    now_str = datetime.now().strftime("%H:%M:%S")
    lines = []
    for record in records:
        level = str(record.get("level", "INFO")).upper()
        text = str(record.get("text", ""))
        if level == "INFO":
            lines.append(f"[{now_str}] {text}")
        else:
            lines.append(f"[{now_str}] [{level}] {text}")
    return lines


def extract_shadowbot_exit_code(line: str) -> int | None:
    match = re.search(r"exitCode\s*:\s*(-?\d+)", line, re.IGNORECASE)
    return int(match.group(1)) if match else None


def build_shadowbot_result(
    success: bool,
    pid: int,
    robot_name: str,
    log_size_str: str,
    last_log: str,
    message: str | None = None,
    exit_code: int | None = None,
    task_log: str | None = None,
) -> str:
    result: dict[str, Any] = {
        "success": success,
        "message": message or f"ShadowBot task completed (pid={pid})",
        "robotName": robot_name,
        "logSize": log_size_str,
        "lastLog": last_log,
    }
    if exit_code is not None:
        result["exitCode"] = exit_code
    if task_log:
        result["taskLog"] = task_log
        if not success:
            result["error"] = task_log
    return json.dumps(result, ensure_ascii=False)


def format_log_size(size: int) -> str:
    return f"{size} B" if size < 1024 else f"{size / 1024:.1f} KB"


def build_shadowbot_pending_result(pid: int) -> str:
    return build_shadowbot_result(
        success=False,
        pid=pid,
        robot_name="-",
        log_size_str="-",
        last_log="-",
        message=f"ShadowBot launched (pid={pid})",
    )


# ──────────────────────────────────────────────────────
#  ShadowBot 任务等待线程
# ──────────────────────────────────────────────────────
class ShadowBotWaitThread(QThread):
    finished_result = Signal(str, str, str)  # command_id, execution_id, result

    def __init__(self, robot_uuid, pid, command_id, execution_id="", ws_thread=None, client_id=''):
        super().__init__()
        self.robot_uuid = robot_uuid
        self.pid = pid
        self.command_id = command_id
        self.execution_id = execution_id
        self.ws_thread = ws_thread
        self.client_id = client_id
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def run(self):
        result = wait_for_shadowbot_task_sync(
            self.robot_uuid, self.pid,
            self.ws_thread, self.client_id,
            self.command_id,
            self._stop_event,
        )
        self.finished_result.emit(self.command_id, self.execution_id, result)


def wait_for_shadowbot_task_sync(
    robot_uuid,
    pid,
    ws_thread=None,
    client_id='',
    command_id='',
    stop_event: threading.Event | None = None,
):
    """同步等待 ShadowBot 任务完成，返回详细信息，同时同步 .tasklog 日志"""
    from datetime import datetime
    
    if not robot_uuid:
        return build_shadowbot_pending_result(pid)
    
    # 日志目录
    log_dir = os.path.join(os.environ.get("LOCALAPPDATA", ""), "ShadowBot", "log")
    today = datetime.now().strftime("%Y%m%d")
    log_file = os.path.join(log_dir, f"{today}.log")
    
    debug_log(f"[DEBUG] Waiting for task completion, log_file={log_file}")
    
    # 找到当前日志大小
    last_size = 0
    if os.path.exists(log_file):
        last_size = os.path.getsize(log_file)
    
    # 默认持续等待 ShadowBot 自身结束日志；可通过环境变量设置上限。
    max_wait = get_shadowbot_wait_timeout_seconds()
    check_interval = 0.5
    
    # 标记和收集信息
    task_started = False
    robot_name = "-"
    last_log = "-"
    last_tasklog_text = "-"

    # 追踪 .tasklog 文件的读取位置
    tasklog_read_positions = {}  # filepath -> last_size

    def build_finished_result(current_last_log: str, final_size: int):
        exit_code = extract_shadowbot_exit_code(current_last_log)
        success = exit_code in (None, 0)
        task_log = last_tasklog_text if last_tasklog_text != "-" else None
        message = (
            f"ShadowBot task completed (pid={pid})"
            if success
            else f"ShadowBot task failed (pid={pid}, exitCode={exit_code}): {task_log or current_last_log}"
        )
        return build_shadowbot_result(
            success,
            pid,
            robot_name,
            format_log_size(final_size),
            current_last_log,
            message=message,
            exit_code=exit_code,
            task_log=task_log,
        )

    # 记录所有已知文件的当前大小，只读取增量
    initial_files = find_tasklog_files()
    for tlf in initial_files:
        try:
            tasklog_read_positions[tlf] = os.path.getsize(tlf)
        except Exception as e:
            debug_log(f"[shadowbot] initial tasklog stat failed: {tlf}: {e}", logging.DEBUG)

    started_waiting_at = time.monotonic()
    while True:
        if stop_event and stop_event.wait(check_interval):
            return build_shadowbot_result(
                success=False,
                pid=pid,
                robot_name=robot_name if task_started else "-",
                log_size_str="-",
                last_log=last_log if task_started else "-",
                message=f"ShadowBot launched (pid={pid}) - wait cancelled",
            )
        if not stop_event:
            time.sleep(check_interval)
        if max_wait is not None and time.monotonic() - started_waiting_at >= max_wait:
            break

        # 扫描 .tasklog 文件并同步日志
        if ws_thread and client_id:
            try:
                for _, records in read_new_tasklog_records(tasklog_read_positions):
                    if records:
                        last_tasklog_text = records[-1].get("text", "").strip() or last_tasklog_text
                    log_texts = format_tasklog_sync_lines(records)
                    ws_thread.send({
                        "type": "LOG_SYNC",
                        "logs": log_texts
                    })
            except Exception as e:
                debug_log(f"[shadowbot] tasklog sync failed: {e}", logging.DEBUG)

        if not os.path.exists(log_file):
            continue

        try:
            with open(log_file, "r", encoding="utf-8", errors="ignore") as f:
                f.seek(last_size)
                new_lines = f.readlines()
                
                for line in new_lines:
                    # 更新最后日志
                    last_log = line.strip()
                    
                    # 检测任务开始（包含 robot_uuid）
                    if robot_uuid in line:
                        lower_line = line.lower()
                        if any(keyword in lower_line for keyword in TASK_START_KEYWORDS):
                            task_started = True
                            debug_log(f"[DEBUG] Task started: {line.strip()}")
                            # 提取机器人名称
                            match = re.search(r'taskName:([^,，]+)', line)
                            if match:
                                robot_name = match.group(1).strip()
                    
                    # 任务结束后续日志（不再要求 robot_uuid，因为 ShadowBot 日志中任务结束后不再打印 appId）
                    if task_started:
                        lower_line = line.lower()
                        # 检测任务结束
                        if TASK_END_KEYWORDS[0] in lower_line:
                            debug_log(f"[DEBUG] Task ended: {line.strip()}")
                            # 获取最终日志大小
                            f.seek(0, 2)  # 移动到文件末尾
                            final_size = f.tell()
                            return build_finished_result(last_log, final_size)
                        # 检测任务退出
                        if TASK_END_KEYWORDS[1] in lower_line:
                            debug_log(f"[DEBUG] Task closed: {line.strip()}")
                            f.seek(0, 2)
                            final_size = f.tell()
                            return build_finished_result(last_log, final_size)
                        # 检测引擎退出
                        if TASK_END_KEYWORDS[2] in lower_line:
                            debug_log(f"[DEBUG] Engine exited: {line.strip()}")
                            f.seek(0, 2)
                            final_size = f.tell()
                            return build_finished_result(last_log, final_size)
                
                # 更新文件位置
                last_size = f.tell()
                
        except Exception as e:
            debug_log(f"[shadowbot] log read failed: {e}", logging.DEBUG)
            continue
    
    return build_shadowbot_result(
        success=False,
        pid=pid,
        robot_name=robot_name if task_started else "-",
        log_size_str="-",
        last_log=last_log if task_started else "-",
        message=f"ShadowBot launched (pid={pid}) - timeout waiting for completion",
    )


# ──────────────────────────────────────────────────────
#  配置持久化
# ──────────────────────────────────────────────────────
CONFIG_FILE = os.path.join(BASE_DIR, '.config_rebuild.json')


def _protect_token(token: str) -> str:
    """使用 Windows DPAPI 加密 token；失败时返回明文兼容值。"""
    if not token:
        return ""
    try:
        import ctypes
        from ctypes import wintypes

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]

        raw = token.encode("utf-8")
        in_blob = DATA_BLOB(len(raw), ctypes.cast(ctypes.create_string_buffer(raw), ctypes.POINTER(ctypes.c_byte)))
        out_blob = DATA_BLOB()
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        if not crypt32.CryptProtectData(
            ctypes.byref(in_blob),
            "xbot_client_token",
            None,
            None,
            None,
            0,
            ctypes.byref(out_blob),
        ):
            raise ctypes.WinError()
        try:
            encrypted = ctypes.string_at(out_blob.pbData, out_blob.cbData)
            return "dpapi:" + base64.b64encode(encrypted).decode("ascii")
        finally:
            if out_blob.pbData:
                kernel32.LocalFree(out_blob.pbData)
    except Exception as e:
        debug_log(f"[config] token protect failed, fallback to plain text: {e}")
        return token


def _unprotect_token(value: str) -> str:
    """解密 Windows DPAPI token；兼容旧明文。"""
    if not value:
        return ""
    if not value.startswith("dpapi:"):
        return value
    try:
        import ctypes
        from ctypes import wintypes

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]

        encrypted = base64.b64decode(value[6:])
        in_blob = DATA_BLOB(len(encrypted), ctypes.cast(ctypes.create_string_buffer(encrypted), ctypes.POINTER(ctypes.c_byte)))
        out_blob = DATA_BLOB()
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        if not crypt32.CryptUnprotectData(
            ctypes.byref(in_blob),
            None,
            None,
            None,
            None,
            0,
            ctypes.byref(out_blob),
        ):
            raise ctypes.WinError()
        try:
            decrypted = ctypes.string_at(out_blob.pbData, out_blob.cbData)
            return decrypted.decode("utf-8")
        finally:
            if out_blob.pbData:
                kernel32.LocalFree(out_blob.pbData)
    except Exception as e:
        debug_log(f"[config] token unprotect failed, using empty token: {e}")
        return ""


def _write_config_file(config: dict):
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def sanitize_ws_url(url: str) -> str:
    from urllib.parse import urlparse

    normalized = url.strip()
    parsed = urlparse(normalized)
    host = (parsed.hostname or '').lower()
    is_local = host in ('127.0.0.1', 'localhost', '::1')

    if normalized.startswith('https://'):
        return normalized.replace('https://', 'wss://', 1)
    if normalized.startswith('http://'):
        return normalized.replace('http://', 'ws://', 1)
    if normalized.startswith('ws://') and not is_local:
        if not parsed.port or parsed.port == 80:
            return normalized.replace('ws://', 'wss://', 1)
    return normalized


def load_config():
    """加载保存的配置"""
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                config = json.load(f)
                raw_token = config.get("token", "")
                config["token"] = _unprotect_token(raw_token)
                if raw_token and not raw_token.startswith("dpapi:"):
                    try:
                        migrated = dict(config)
                        migrated["token"] = _protect_token(config["token"])
                        _write_config_file(migrated)
                        debug_log("[config] migrated plain-text token to DPAPI storage")
                    except Exception as e:
                        debug_log(f"[config] token migration failed: {e}")
                return config
    except Exception as e:
        debug_log(f"[config] load failed: {e}")
    return {}

def save_config(config):
    """保存配置"""
    try:
        to_save = dict(config)
        to_save["token"] = _protect_token(to_save.get("token", ""))
        _write_config_file(to_save)
    except Exception as e:
        debug_log(f"[config] save failed: {e}")

def load_client_id():
    """从 Windows MachineGuid 获取机器唯一标识"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Cryptography") as key:
            machine_guid, _ = winreg.QueryValueEx(key, "MachineGuid")
            return machine_guid
    except Exception as e:
        debug_log(f"[client-id] MachineGuid lookup failed: {e}", logging.DEBUG)
    # fallback: 计算机名 + 硬盘序列号
    try:
        hostname = os.environ.get("COMPUTERNAME", os.environ.get("HOSTNAME", ""))
        result = subprocess.run(
            'wmic diskdrive get SerialNumber', shell=True,
            capture_output=True, text=True, timeout=5
        )
        serial = result.stdout.strip().split('\n')[-1].strip()
        if serial:
            import hashlib
            raw = f"{hostname}:{serial}"
            return hashlib.sha256(raw.encode()).hexdigest()[:12]
    except Exception as e:
        debug_log(f"[client-id] disk serial fallback failed: {e}", logging.DEBUG)
    # 最后兜底：仅用主机名（至少同机器稳定）
    hostname = os.environ.get("COMPUTERNAME", os.environ.get("HOSTNAME", "unknown"))
    return f"fallback-{hostname}"


# ──────────────────────────────────────────────────────
#  主窗口
# ──────────────────────────────────────────────────────
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Xbot_bot")
        self.setMinimumSize(920, 600)
        self.resize(1060, 660)

        self.ws_thread    = None
        self.is_connected = False
        self.is_connecting = False
        self._active_execution_id: str = ""

        # 加载保存的配置
        self._saved_config = load_config()

        self._setup_ui()

        if self._saved_config.get('url'):
            app = QApplication.instance()
            if app:
                app.processEvents()
            self._do_connect()

    def _setup_ui(self):
        root = QWidget()
        self.setCentralWidget(root)

        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_sidebar())

        self._content_area = QWidget()
        self._content_area.setStyleSheet(f"background:{C_BG};")
        self._content_layout = QVBoxLayout(self._content_area)
        self._content_layout.setContentsMargins(28, 24, 28, 24)
        layout.addWidget(self._content_area, 1)

        # 创建所有页面，保存引用
        self._pages = {}
        self._pages["home"] = self._create_page_home()
        self._pages["remote"] = self._create_page_remote()
        self._pages["about"] = self._create_page_about()

        self._content_layout.addWidget(self._pages["home"])
        self._content_layout.addWidget(self._pages["remote"])
        self._content_layout.addWidget(self._pages["about"])

        self._show_page("home")

    def _build_sidebar(self):
        bar = QWidget()
        bar.setFixedWidth(180)
        bar.setStyleSheet(f"background:{C_SIDEBAR};")

        v = QVBoxLayout(bar)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        name = QLabel("Xbot_bot")
        name.setStyleSheet(
            "color:#FFFFFF; font-size:15px; font-weight:600;"
            f"padding:18px 16px 14px 16px; background:{C_SIDEBAR};"
        )
        v.addWidget(name)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background:#2E2E2E; margin:0 16px;")
        v.addWidget(sep)
        v.addSpacing(6)

        nav = [
            ("home",     "首页"),
            ("apps",     "应用管理"),
            ("commands", "指令管理"),
            ("account",  "账户"),
            ("remote",   "远程控制"),
            ("settings", "设置"),
            ("about",    "关于"),
        ]

        self._nav_btns = {}
        for pid, label in nav:
            btn = QPushButton(label)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setMinimumHeight(36)
            btn.clicked.connect(lambda _, p=pid: self._show_page(p))
            self._nav_btns[pid] = btn
            v.addWidget(btn)

        v.addStretch()

        self._sb_status = QLabel("● 未连接")
        self._sb_status.setStyleSheet(
            f"color:{C_RED}; font-size:11px; padding:10px 16px;"
        )
        v.addWidget(self._sb_status)

        self._refresh_nav("home")
        return bar

    def _nav_btn_style(self, active: bool) -> str:
        if active:
            return (
                f"QPushButton{{background:{C_SIDEBAR_H}; color:#FFFFFF;"
                f"border:none; padding:8px 16px; text-align:left;"
                f"font-size:13px; border-radius:0;}}"
            )
        return (
            f"QPushButton{{background:transparent; color:{C_TEXT_M};"
            f"border:none; padding:8px 16px; text-align:left;"
            f"font-size:13px; border-radius:0;}}"
            f"QPushButton:hover{{background:{C_SIDEBAR_H}; color:#FFFFFF;}}"
        )

    def _refresh_nav(self, active_id: str):
        for pid, btn in self._nav_btns.items():
            btn.setStyleSheet(self._nav_btn_style(pid == active_id))

    def _show_page(self, pid: str):
        # 隐藏所有页面，显示目标页面
        for page_id, page_widget in self._pages.items():
            page_widget.setVisible(page_id == pid)
        # 未实现的页面
        if pid not in self._pages:
            self._pages["home"].setVisible(True)
        self._refresh_nav(pid)

    def _create_page_home(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        t = QLabel("首页")
        t.setStyleSheet("font-size:20px; font-weight:600; color:#111;")
        v.addWidget(t)
        v.addStretch()
        return w

    def _create_page_remote(self):
        w = QWidget()
        w.setStyleSheet(f"background:{C_BG};")
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)

        title = QLabel("远程控制")
        title.setStyleSheet("font-size:20px; font-weight:600; color:#111;")
        v.addWidget(title)

        status_row = QWidget()
        sr = QHBoxLayout(status_row)
        sr.setContentsMargins(0, 0, 0, 0)
        sr.setSpacing(24)

        def info_pair(label_text):
            pair = QWidget()
            ph = QHBoxLayout(pair)
            ph.setContentsMargins(0, 0, 0, 0)
            ph.setSpacing(6)
            lbl = QLabel(label_text)
            lbl.setStyleSheet(f"color:{C_TEXT_S}; font-size:12px;")
            val = QLabel("—")
            val.setStyleSheet("color:#111; font-size:12px;")
            ph.addWidget(lbl)
            ph.addWidget(val)
            return pair, val

        srv_pair, self._srv_val = info_pair("服务器")
        cid_pair, self._cid_val = info_pair("客户端 ID")
        sta_pair, self._sta_val = info_pair("状态")
        self._sta_val.setStyleSheet(f"color:{C_RED}; font-size:12px; font-weight:600;")

        for p in (srv_pair, cid_pair, sta_pair):
            sr.addWidget(p)
        sr.addStretch()
        v.addWidget(status_row)

        v.addWidget(self._hline())

        form = QWidget()
        fv = QVBoxLayout(form)
        fv.setContentsMargins(0, 0, 0, 0)
        fv.setSpacing(8)

        # 加载上次保存的配置作为默认值
        saved_url = self._saved_config.get('url', 'ws://127.0.0.1:8000/api/v1/ws')
        saved_token = self._saved_config.get('token', '')
        saved_name = self._saved_config.get('clientName', '')

        self._url_input = self._field(
            "WebSocket URL", saved_url
        )
        self._tok_input = self._field(
            "Token",
            saved_token,
            placeholder="认证令牌（可选）",
            password=True,
        )
        self._name_input = self._field("客户端名称", saved_name, placeholder="输入名称便于服务端区分（留空使用计算机名）")

        fv.addWidget(self._url_input[0])
        fv.addWidget(self._tok_input[0])
        fv.addWidget(self._name_input[0])

        btn_row = QHBoxLayout()
        self._conn_btn = QPushButton("连接")
        self._conn_btn.setFixedSize(80, 30)
        self._conn_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._conn_btn.setStyleSheet(self._primary_btn_style())
        self._conn_btn.clicked.connect(self._toggle_connection)
        btn_row.addWidget(self._conn_btn)

        self._reg_btn = QPushButton("Find ShadowBot")
        self._reg_btn.setFixedSize(100, 30)
        self._reg_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._reg_btn.setStyleSheet(self._ghost_btn_style())
        self._reg_btn.clicked.connect(self._find_shadowbot)
        btn_row.addWidget(self._reg_btn)

        btn_row.addStretch()
        fv.addLayout(btn_row)

        v.addWidget(form)
        v.addWidget(self._hline())

        log_header = QHBoxLayout()
        log_lbl = QLabel("Log")
        log_lbl.setStyleSheet(f"font-size:11px; font-weight:600; color:{C_TEXT_S}; letter-spacing:1px;")
        log_header.addWidget(log_lbl)
        log_header.addStretch()

        clr_btn = QPushButton("Clear")
        clr_btn.setFixedSize(52, 22)
        clr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clr_btn.setStyleSheet(self._ghost_btn_style())
        clr_btn.clicked.connect(self._clear_log)
        log_header.addWidget(clr_btn)
        v.addLayout(log_header)

        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setStyleSheet("""
            QTextEdit {
                background: #0F0F0F;
                color: #C8C8C8;
                font-family: "Cascadia Code", "JetBrains Mono", Consolas, monospace;
                font-size: 12px;
                border: none;
                border-radius: 4px;
                padding: 10px 12px;
                selection-background-color: #333;
            }
        """)
        self._log.append("ready.")
        v.addWidget(self._log, 1)

        return w

    def _create_page_about(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)

        t = QLabel("关于")
        t.setStyleSheet("font-size:20px; font-weight:600; color:#111;")
        v.addWidget(t)

        lines = [
            ("版本", "1.0.0"),
            ("技术栈", "Python · PySide6"),
        ]
        for k, val in lines:
            row = QLabel(f"<b>{k}</b>　{val}")
            row.setStyleSheet(f"color:{C_TEXT_S}; font-size:13px;")
            v.addWidget(row)

        v.addStretch()
        return w

    def _field(self, label: str, default: str = "", placeholder: str = "", password: bool = False):
        container = QWidget()
        h = QHBoxLayout(container)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)

        lbl = QLabel(label)
        lbl.setFixedWidth(110)
        lbl.setStyleSheet(f"color:{C_TEXT_S}; font-size:12px;")
        h.addWidget(lbl)

        edit = QLineEdit(default)
        if password:
            edit.setEchoMode(QLineEdit.EchoMode.Password)
        edit.setPlaceholderText(placeholder)
        edit.setFixedHeight(28)
        edit.setStyleSheet(f"""
            QLineEdit {{
                border: 1px solid {C_BORDER};
                border-radius: 3px;
                padding: 0 8px;
                font-size:12px;
                color:#111;
                background:#FFFFFF;
            }}
            QLineEdit:focus {{
                border-color: #999;
            }}
            QLineEdit:disabled {{
                background: #F0F0F0;
                color: #999;
            }}
        """)
        h.addWidget(edit)

        if password:
            toggle_btn = QPushButton("显示")
            toggle_btn.setCheckable(True)
            toggle_btn.setFixedSize(52, 28)
            toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            toggle_btn.setStyleSheet(self._ghost_btn_style())

            def toggle_password_visibility(checked: bool):
                edit.setEchoMode(
                    QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
                )
                toggle_btn.setText("隐藏" if checked else "显示")

            toggle_btn.toggled.connect(toggle_password_visibility)
            h.addWidget(toggle_btn)

        return container, edit

    def _hline(self):
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background:{C_BORDER};")
        return sep

    def _primary_btn_style(self):
        return f"""
            QPushButton {{
                background:{C_BLUE}; color:#fff;
                border:none; border-radius:3px;
                font-size:12px; font-weight:600;
            }}
            QPushButton:hover {{ background:#1D4ED8; }}
            QPushButton:disabled {{ background:#93C5FD; }}
        """

    def _danger_btn_style(self):
        return f"""
            QPushButton {{
                background:{C_RED}; color:#fff;
                border:none; border-radius:3px;
                font-size:12px; font-weight:600;
            }}
            QPushButton:hover {{ background:#B91C1C; }}
        """

    def _ghost_btn_style(self):
        return f"""
            QPushButton {{
                background:transparent; color:{C_TEXT_S};
                border:1px solid {C_BORDER}; border-radius:3px;
                font-size:11px;
            }}
            QPushButton:hover {{ background:{C_BORDER}; }}
        """

    def _toggle_connection(self):
        if self.is_connected or self.is_connecting:
            self._do_disconnect()
        else:
            self._do_connect()

    def _do_connect(self):
        if self.is_connecting or self.is_connected:
            return

        url = sanitize_ws_url(self._url_input[1].text())
        token = self._tok_input[1].text().strip()
        client_name = self._name_input[1].text().strip()
        if not url:
            return

        # 保存配置（合并已有配置，不覆盖 clientId）
        config = load_config()
        config.update({
            'url': url,
            'token': token,
            'clientName': client_name,
        })
        save_config(config)

        self.is_connecting = True
        self._conn_btn.setEnabled(True)
        self._conn_btn.setText("取消连接")
        self._conn_btn.setStyleSheet(self._danger_btn_style())
        self._set_connection_inputs_enabled(False)
        self._set_status_label("连接中", C_BLUE)
        self._set_sidebar_status("● 连接中", C_BLUE)
        self._log_msg("connecting...")

        self.ws_thread = WebSocketThread(url, token or None, client_name or None)
        self.ws_thread.message_received.connect(self._on_message)
        self.ws_thread.connected.connect(self._on_connected)
        self.ws_thread.disconnected.connect(self._on_disconnected)
        self.ws_thread.error.connect(self._on_error)
        self.ws_thread.retrying.connect(self._on_retrying)
        self.ws_thread.start()

    def _do_disconnect(self):
        was_connecting = self.is_connecting
        self.is_connecting = False
        self._stop_shadowbot_wait_threads(wait_ms=1000)
        if self.ws_thread:
            self.ws_thread.stop()
            self.ws_thread = None
        self._set_connected(False)
        self._log_msg("connection cancelled." if was_connecting else "disconnected.")

    def _on_connected(self):
        if self.sender() is not self.ws_thread:
            return
        url = self._url_input[1].text()
        cid = self.ws_thread.client_id if self.ws_thread else 'unknown'
        self._srv_val.setText(url)
        self._cid_val.setText(cid)
        self.is_connecting = False
        self._set_connected(True)
        self._log_msg(f"connected  id={cid}")

    def _on_retrying(self, count: int):
        if self.sender() is not self.ws_thread:
            return
        self.is_connected = False
        self.is_connecting = True
        self._conn_btn.setText("取消连接")
        self._conn_btn.setStyleSheet(self._danger_btn_style())
        self._conn_btn.setEnabled(True)
        self._set_connection_inputs_enabled(False)
        self._set_status_label(f"重连中({count})", C_BLUE)
        self._set_sidebar_status(f"● 重连中({count})", C_BLUE)

    def _on_disconnected(self):
        thread = self.sender()
        if thread is not self.ws_thread:
            return
        should_reconnect = bool(
            thread
            and getattr(thread, "_running", False)
            and getattr(thread, "_should_reconnect", False)
        )
        if should_reconnect:
            self.is_connected = False
            self.is_connecting = True
            self._conn_btn.setText("取消连接")
            self._conn_btn.setStyleSheet(self._danger_btn_style())
            self._conn_btn.setEnabled(True)
            self._set_connection_inputs_enabled(False)
            self._set_status_label("重连中", C_BLUE)
            self._set_sidebar_status("● 重连中", C_BLUE)
            self._log_msg("disconnected, reconnecting...")
            return

        self.is_connecting = False
        self._set_connected(False)
        self.ws_thread = None
        self._log_msg("disconnected.")

    def _on_error(self, err: str):
        self._log_msg(f"error: {err}")
        thread = self.sender()
        should_reconnect = bool(
            thread is self.ws_thread
            and thread
            and getattr(thread, "_running", False)
            and getattr(thread, "_should_reconnect", False)
        )
        if should_reconnect:
            self.is_connected = False
            self.is_connecting = True
            self._conn_btn.setEnabled(True)
            self._conn_btn.setText("取消连接")
            self._conn_btn.setStyleSheet(self._danger_btn_style())
            self._set_connection_inputs_enabled(False)
            self._set_status_label("连接异常，等待重连", C_BLUE)
            self._set_sidebar_status("● 等待重连", C_BLUE)
            return

        self.is_connecting = False
        self._conn_btn.setEnabled(True)
        self._conn_btn.setText("连接")
        self._conn_btn.setStyleSheet(self._primary_btn_style())
        self._set_connection_inputs_enabled(True)
        self._set_status_label("连接失败", C_RED)
        self._set_sidebar_status("● 连接失败", C_RED)

    def _handle_error_message(self, data: dict):
        msg = data.get("message", "未知错误")
        self._log_msg(f"[ERROR] {msg}")
        if "令牌" in msg:
            self._do_disconnect()

    def _handle_stop_client(self, data: dict):
        msg = data.get("message", "")
        self._log_msg(f"[STOP_CLIENT] sending Ctrl+Alt+Q {msg}".strip())
        self._send_ctrl_alt_q()
        for thread in getattr(self, '_shadowbot_wait_threads', []):
            if thread.isRunning():
                thread.stop()
        ws_thread = self.ws_thread
        if "令牌" in msg and ws_thread:
            ws_thread.stop()

    def _handle_request_token(self, data: dict):
        request_id = data.get("requestId", "")
        token = extract_shadowbot_token()
        self._log_msg(f"[REQUEST_TOKEN] requestId={request_id}, token={'found' if token else 'not found'}")
        ws_thread = self.ws_thread
        if ws_thread:
            self._send_ws_message({
                "type": "TOKEN_RESPONSE",
                "clientId": ws_thread.client_id,
                "requestId": request_id,
                "payload": {"token": token or ""}
            })

    def _handle_request_screenshot(self, data: dict):
        request_id = data.get("requestId", "")
        profile = str(data.get("profile", "detail") or "detail").lower()
        is_preview = profile == "preview"
        jpeg_quality_raw = data.get(
            "jpegQuality",
            PREVIEW_SCREENSHOT_JPEG_QUALITY if is_preview else 96,
        )
        try:
            jpeg_quality = int(jpeg_quality_raw)
        except (TypeError, ValueError):
            jpeg_quality = PREVIEW_SCREENSHOT_JPEG_QUALITY if is_preview else 96
        jpeg_quality = max(1, min(100, jpeg_quality))
        max_width_raw = data.get(
            "maxWidth",
            PREVIEW_SCREENSHOT_MAX_WIDTH if is_preview else None,
        )
        max_width = None
        try:
            if max_width_raw is not None:
                max_width = max(1, int(max_width_raw))
        except (TypeError, ValueError):
            max_width = PREVIEW_SCREENSHOT_MAX_WIDTH if is_preview else None
        payload: dict[str, Any]
        try:
            screen = QGuiApplication.primaryScreen()
            if screen is None:
                raise RuntimeError("未检测到可用屏幕")
            pixmap = screen.grabWindow(0)
            if pixmap.isNull():
                raise RuntimeError("截图失败，未获取到屏幕内容")
            original_width = pixmap.width()
            original_height = pixmap.height()
            if max_width and original_width > max_width:
                pixmap = pixmap.scaledToWidth(
                    max_width,
                    Qt.TransformationMode.SmoothTransformation,
                )

            byte_array = QByteArray()
            buffer = QBuffer(byte_array)
            if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
                raise RuntimeError("截图缓冲区打开失败")
            image_format = "JPG"
            mime_type = "image/jpeg"
            if not pixmap.save(buffer, image_format, jpeg_quality):
                byte_array.clear()
                buffer.close()
                if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
                    raise RuntimeError("截图缓冲区重新打开失败")
                image_format = "PNG"
                mime_type = "image/png"
                if not pixmap.save(buffer, image_format):
                    raise RuntimeError("截图编码失败")
            image_base64 = bytes(byte_array.toBase64()).decode("ascii")
            payload = {
                "success": True,
                "imageBase64": image_base64,
                "mimeType": mime_type,
                "capturedAt": int(time.time() * 1000),
                "profile": profile,
                "jpegQuality": jpeg_quality,
                "maxWidth": max_width,
                "width": pixmap.width(),
                "height": pixmap.height(),
            }
            self._log_msg(
                f"[REQUEST_SCREENSHOT] requestId={request_id}, profile={profile}, quality={jpeg_quality}, maxWidth={max_width}, size={original_width}x{original_height}->{pixmap.width()}x{pixmap.height()}, format={image_format}, captured"
            )
        except Exception as e:
            payload = {
                "success": False,
                "error": str(e),
                "profile": profile,
                "jpegQuality": jpeg_quality,
                "maxWidth": max_width,
            }
            self._log_msg(
                f"[REQUEST_SCREENSHOT] requestId={request_id}, profile={profile}, failed: {e}"
            )

        ws_thread = self.ws_thread
        if ws_thread:
            self._send_ws_message({
                "type": "SCREENSHOT_RESPONSE",
                "clientId": ws_thread.client_id,
                "requestId": request_id,
                "payload": payload,
            })

    def _handle_remote_pointer(self, data: dict):
        request_id = data.get("requestId", "")
        action = str(data.get("action", "click") or "click").lower()
        button = str(data.get("button", "left") or "left").lower()
        try:
            x = int(round(float(data.get("x", 0))))
            y = int(round(float(data.get("y", 0))))
            screen = QGuiApplication.primaryScreen()
            if screen is None:
                raise RuntimeError("未检测到可用屏幕")
            geometry = screen.geometry()
            x = max(geometry.left(), min(geometry.right(), x))
            y = max(geometry.top(), min(geometry.bottom(), y))
            if action != "click":
                raise RuntimeError(f"不支持的远程指针动作: {action}")
            send_mouse_click(x, y, button)
            payload = {"success": True, "action": action, "button": button, "x": x, "y": y}
            self._log_msg(f"[REMOTE_POINTER] {button} click at ({x}, {y})")
        except Exception as e:
            payload = {
                "success": False,
                "action": action,
                "button": button,
                "error": str(e),
            }
            self._log_msg(f"[REMOTE_POINTER] failed: {e}")

        ws_thread = self.ws_thread
        if ws_thread:
            self._send_ws_message({
                "type": "REMOTE_POINTER_RESULT",
                "clientId": ws_thread.client_id,
                "requestId": request_id,
                "payload": payload,
            })

    def _handle_remote_text(self, data: dict):
        request_id = data.get("requestId", "")
        text = data.get("text", "")
        if not isinstance(text, str):
            text = str(text)
        try:
            send_keyboard_text(text, press_enter=True)
            payload = {
                "success": True,
                "textLength": len(text),
            }
            self._log_msg(f"[REMOTE_TEXT] typed {len(text)} chars and pressed Enter")
        except Exception as e:
            payload = {
                "success": False,
                "textLength": len(text),
                "error": str(e),
            }
            self._log_msg(f"[REMOTE_TEXT] failed: {e}")

        ws_thread = self.ws_thread
        if ws_thread:
            self._send_ws_message({
                "type": "REMOTE_TEXT_RESULT",
                "clientId": ws_thread.client_id,
                "requestId": request_id,
                "payload": payload,
            })

    def _handle_remote_key(self, data: dict):
        request_id = data.get("requestId", "")
        action = str(data.get("action", "") or "").lower()
        try:
            count = int(data.get("count", 1) or 1)
        except (TypeError, ValueError):
            count = 1
        try:
            if action == "backspace":
                send_keyboard_backspace(count)
            elif action == "clear":
                send_keyboard_select_all_delete()
            else:
                raise RuntimeError(f"不支持的远程按键动作: {action}")
            payload = {
                "success": True,
                "action": action,
                "count": count,
            }
            self._log_msg(f"[REMOTE_KEY] {action}")
        except Exception as e:
            payload = {
                "success": False,
                "action": action,
                "count": count,
                "error": str(e),
            }
            self._log_msg(f"[REMOTE_KEY] failed: {e}")

        ws_thread = self.ws_thread
        if ws_thread:
            self._send_ws_message({
                "type": "REMOTE_KEY_RESULT",
                "clientId": ws_thread.client_id,
                "requestId": request_id,
                "payload": payload,
            })

    def _start_shadowbot_wait(
        self,
        robot_uuid: str | None,
        pid: int,
        command_id: str,
        execution_id: str,
        output: str,
    ):
        self._log_msg(f"{output}, waiting for task completion...")
        ws_thread = self.ws_thread
        if not ws_thread:
            self._send_cmd_result(
                command_id=command_id,
                execution_id=execution_id,
                success=False,
                output="WebSocket disconnected before ShadowBot wait started",
            )
            return

        ws_thread._suppress_monitor_sync = True
        wait_thread = ShadowBotWaitThread(
            robot_uuid,
            pid,
            command_id,
            execution_id,
            ws_thread,
            ws_thread.client_id,
        )
        wait_thread.finished_result.connect(self._on_shadowbot_finished)
        wait_thread.start()
        self._shadowbot_wait_threads = getattr(self, '_shadowbot_wait_threads', [])
        self._shadowbot_wait_threads.append(wait_thread)

    def _handle_cmd_start(self, data: dict):
        payload = data.get("data", {})
        app_id = payload.get("appId", "")
        params = payload.get("params", {})
        command_id = payload.get("commandId", "")
        self._active_execution_id = str(payload.get("executionId", "") or "")
        self._log_msg(f"[CMD_START] appId={app_id} params={params} commandId={command_id}")
        if not app_id:
            self._send_cmd_result(
                command_id=command_id,
                success=False,
                output="CMD_START missing appId",
            )
            return
        if not isinstance(params, dict):
            self._send_cmd_result(
                command_id=command_id,
                success=False,
                output="CMD_START params must be an object",
            )
            return

        try:
            shadowbot_params = dict(params)
            shadowbot_params["robot-uuid"] = app_id
            shadowbot_uri, _ = build_shadowbot_uri(shadowbot_params)
            result = run_command(shadowbot_uri)
        except Exception as e:
            self._send_cmd_result(
                command_id=command_id,
                success=False,
                output=f"CMD_START failed before launch: {e}",
            )
            return
        output = result.get("output", "")
        pid = result.get("pid")
        shadowbot_args = result.get("shadowbot_args", "")
        robot_uuid = extract_robot_uuid(shadowbot_args)

        if result.get("kind") == "shadowbot" and result.get("success") and isinstance(pid, int):
            self._start_shadowbot_wait(
                robot_uuid,
                pid,
                command_id,
                self._active_execution_id,
                output,
            )
            return

        self._log_msg(
            f"[result] {output[:200]}..." if len(output) > 200 else f"[result] {output}"
        )
        self._send_cmd_result(
            command_id=command_id,
            success=bool(result.get("success", False)),
            output=output,
        )

    def _handle_command_message(self, body: str):
        self._log_msg(f"[command] {body}")
        result = run_command(body)
        output = result.get("output", "")
        self._log_msg(f"[result] {output[:200]}..." if len(output) > 200 else f"[result] {output}")
        self._send_ws_message({
            "type": "result",
            "content": output,
            "success": bool(result.get("success", False)),
        })

    def _on_message(self, raw: str):
        try:
            d    = json.loads(raw)
            kind = d.get("type", "")

            if kind == "ERROR":
                self._handle_error_message(d)
                return

            if kind == "STOP_CLIENT":
                self._handle_stop_client(d)
                return

            if kind == "REQUEST_TOKEN":
                self._handle_request_token(d)
                return

            if kind == "REQUEST_SCREENSHOT":
                self._handle_request_screenshot(d)
                return

            if kind == "REMOTE_POINTER":
                self._handle_remote_pointer(d)
                return

            if kind == "REMOTE_TEXT":
                self._handle_remote_text(d)
                return

            if kind == "REMOTE_KEY":
                self._handle_remote_key(d)
                return

            if kind == "CMD_START":
                self._handle_cmd_start(d)
                return

            if kind == "REGISTERED":
                message = d.get("message", "") or "验证成功"
                self._log_msg(f"[AUTH] {message}")
                return

            if kind == "HEARTBEAT_ACK":
                return

            body = d.get("content", raw)

            if kind == "command":
                self._handle_command_message(body)
            else:
                self._log_msg(f"[{kind}] {body}" if kind else body)
        except Exception as e:
            debug_log(f"[ui] message handling failed: {e}", logging.WARNING)
            self._log_msg(raw)

    def _on_shadowbot_finished(self, command_id, execution_id, result):
        self._log_msg(f"[result] {result[:200]}..." if len(result) > 200 else f"[result] {result}")
        # 清理已完成的 wait thread，若全部完成则恢复 monitor_loop 的 tasklog 同步
        threads = getattr(self, '_shadowbot_wait_threads', [])
        sender_thread = self.sender()
        self._shadowbot_wait_threads = [
            t for t in threads if t is not sender_thread and t.isRunning()
        ]
        ws_thread = self.ws_thread
        if not self._shadowbot_wait_threads and ws_thread:
            ws_thread._suppress_monitor_sync = False
        success = False
        try:
            parsed_result = json.loads(result)
            success = bool(parsed_result.get("success", False))
        except (TypeError, ValueError, json.JSONDecodeError):
            success = False
        self._send_cmd_result(
            command_id=command_id,
            execution_id=execution_id,
            success=success,
            output=result,
        )

    def _send_ws_message(self, payload: dict):
        if self.ws_thread:
            self.ws_thread.send(payload)

    def _send_cmd_result(
        self,
        command_id: str,
        success: bool,
        output: str,
        execution_id: str | None = None,
    ):
        resolved_execution_id = execution_id if execution_id is not None else self._active_execution_id
        self._send_ws_message({
            "type": "CMD_RESULT",
            "data": {
                "id": command_id,
                "executionId": resolved_execution_id,
                "success": success,
                "output": output,
            }
        })
        if execution_id is None or execution_id == self._active_execution_id:
            self._active_execution_id = ""

    def _stop_shadowbot_wait_threads(self, wait_ms: int = 1000):
        threads = getattr(self, '_shadowbot_wait_threads', [])
        for thread in threads:
            if thread.isRunning():
                thread.stop()
        for thread in threads:
            if thread.isRunning():
                thread.wait(wait_ms)
        self._shadowbot_wait_threads = [t for t in threads if t.isRunning()]
        ws_thread = self.ws_thread
        if not self._shadowbot_wait_threads and ws_thread:
            ws_thread._suppress_monitor_sync = False

    def _set_status_label(self, text: str, color: str):
        self._sta_val.setText(text)
        self._sta_val.setStyleSheet(f"color:{color}; font-size:12px; font-weight:600;")

    def _set_sidebar_status(self, text: str, color: str):
        self._sb_status.setText(text)
        self._sb_status.setStyleSheet(f"color:{color}; font-size:11px; padding:10px 16px;")

    def _set_connection_inputs_enabled(self, enabled: bool):
        self._url_input[1].setEnabled(enabled)
        self._tok_input[1].setEnabled(enabled)
        self._name_input[1].setEnabled(enabled)

    def _set_connected(self, state: bool):
        self.is_connected = state
        if state:
            self._conn_btn.setText("断开")
            self._conn_btn.setStyleSheet(self._danger_btn_style())
            self._conn_btn.setEnabled(True)
            self._set_connection_inputs_enabled(False)
            self._set_status_label("已连接", C_GREEN)
            self._set_sidebar_status("● 已连接", C_GREEN)
        else:
            self._conn_btn.setText("连接")
            self._conn_btn.setStyleSheet(self._primary_btn_style())
            self._conn_btn.setEnabled(True)
            self._set_connection_inputs_enabled(True)
            self._srv_val.setText("—")
            self._cid_val.setText("—")
            self._set_status_label("未连接", C_RED)
            self._set_sidebar_status("● 未连接", C_RED)

    def _find_shadowbot(self):
        self._log_msg("> searching ShadowBot in registry...")
        shadowbot_path = find_shadowbot_path()
        if shadowbot_path:
            self._log_msg(f"  found: {shadowbot_path}")
        else:
            self._log_msg("  not found in registry")

    def _send_ctrl_alt_q(self):
        """模拟按下 Ctrl+Alt+Q 热键"""
        try:
            send_ctrl_alt_q()
            self._log_msg("[STOP_CLIENT] Ctrl+Alt+Q sent")
        except Exception as e:
            self._log_msg(f"[STOP_CLIENT] failed to send Ctrl+Alt+Q: {e}")

    def _log_msg(self, msg: str):
        self._log.append(msg)
        document = self._log.document()
        while document.blockCount() > MAX_UI_LOG_LINES:
            cursor = self._log.textCursor()
            cursor.movePosition(cursor.MoveOperation.Start)
            cursor.select(cursor.SelectionType.BlockUnderCursor)
            cursor.removeSelectedText()
            cursor.deleteChar()
        sb = self._log.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _clear_log(self):
        self._log.clear()

    def closeEvent(self, event):
        try:
            if self.ws_thread:
                self.ws_thread.stop()
                self.ws_thread.wait(3000)
            self._stop_shadowbot_wait_threads(wait_ms=1000)
        except Exception as e:
            debug_log(f"[ui] close cleanup failed: {e}", logging.WARNING)
        super().closeEvent(event)


# ──────────────────────────────────────────────────────
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # 单例检测：同一台电脑只允许运行一个实例
    singleton = QSharedMemory('XbotClientRebuildSingleton')
    if singleton.attach() or not singleton.create(1):
        sys.exit(0)

    win = MainWindow()
    win.show()
    sys.exit(app.exec())
