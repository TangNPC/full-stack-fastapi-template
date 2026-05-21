"""
Xbot_bot 远程控制客户端
"""
import os
import sys
import json
import struct
import re
import winreg
import subprocess
import time
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QTextEdit, QFrame
)
from PySide6.QtCore import Qt, QThread, Signal, QSharedMemory
import websocket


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


def find_shadowbot_path():
    """从注册表查找 ShadowBot.exe 安装路径"""
    # URL Scheme 注册表（DefaultIcon 包含 exe 路径，格式如 "D:\...\ShadowBot.exe,0"）
    def parse_icon_path(value):
        if not value:
            return None
        value = value.strip('"')
        # 去掉 ",0" 等图标索引后缀
        if ',' in value:
            value = value.rsplit(',', 1)[0]
        if os.path.exists(value):
            return value
        return None

    for hkey, subkey in [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Classes\ShadowBot\DefaultIcon"),
        (winreg.HKEY_CLASSES_ROOT, r"ShadowBot\DefaultIcon"),
    ]:
        try:
            with winreg.OpenKey(hkey, subkey) as key:
                value, _ = winreg.QueryValueEx(key, "")
                result = parse_icon_path(value)
                if result:
                    return result
        except:
            pass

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
                        if name and value and isinstance(value, str):
                            value = value.strip('"')
                            if "ShadowBot.exe" in value:
                                return value
                            elif "shadowbot" in value.lower() and value.endswith(".exe"):
                                return value
                            elif os.path.isdir(value):
                                exe = os.path.join(value, "ShadowBot.exe")
                                if os.path.exists(exe):
                                    return exe
                    except OSError:
                        break
        except WindowsError:
            pass

    # 搜索 Uninstall 注册表（更全面的方式）
    uninstall_guids = [
        r"{CD0C508E-D6A7-48D3-93D7-269FA68A1440}_is1",
    ]
    
    for hkey in [winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER]:
        # 先尝试已知的 GUID
        for guid in uninstall_guids:
            try:
                subkey = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{guid}"
                with winreg.OpenKey(hkey, subkey) as key:
                    display_name, _ = winreg.QueryValueEx(key, "DisplayName")
                    if display_name and "ShadowBot" in str(display_name):
                        install_location, _ = winreg.QueryValueEx(key, "InstallLocation")
                        if install_location:
                            install_location = install_location.strip('"')
                            exe_path = os.path.join(install_location, "ShadowBot.exe")
                            if os.path.exists(exe_path):
                                return exe_path
                            if os.path.exists(install_location):
                                return install_location
            except:
                pass
        
        # 再遍历所有卸载项
        try:
            uninstall_key = winreg.OpenKey(hkey, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")
            for i in range(winreg.QueryInfoKey(uninstall_key)[0]):
                try:
                    name = winreg.EnumKey(uninstall_key, i)
                    full_path = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{name}"
                    with winreg.OpenKey(hkey, full_path) as key:
                        display_name, _ = winreg.QueryValueEx(key, "DisplayName")
                        if display_name and "ShadowBot" in str(display_name):
                            install_location, _ = winreg.QueryValueEx(key, "InstallLocation")
                            if install_location:
                                install_location = install_location.strip('"')
                                exe_path = os.path.join(install_location, "ShadowBot.exe")
                                if os.path.exists(exe_path):
                                    return exe_path
                                if os.path.exists(install_location):
                                    return install_location
                            # 尝试其他可能的路径值
                            for val_name in ["InstallPath", "Path", "Executable"]:
                                try:
                                    val, _ = winreg.QueryValueEx(key, val_name)
                                    if val:
                                        val = str(val).strip('"')
                                        exe_path = os.path.join(val, "ShadowBot.exe")
                                        if os.path.exists(exe_path):
                                            return exe_path
                                        if os.path.exists(val):
                                            return val
                                except:
                                    pass
                except:
                    pass
        except:
            pass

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


def run_command(cmd):
    """执行命令并返回结果（不含 ShadowBot 任务等待）"""
    print(f"[DEBUG run_command ENTRY] cmd={cmd!r}")
    import shlex

    if "shadowbot:run" in cmd.lower():
        shadowbot_path = find_shadowbot_path()
        print(f"[DEBUG] shadowbot_path={shadowbot_path!r}")

        if shadowbot_path:
            try:
                # 保留完整的 shadowbot:Run? 后面的所有参数
                shadowbot_args = cmd.split("?", 1)[1] if "?" in cmd else ""
                
                # 启动 ShadowBot
                full_cmd = f'"{shadowbot_path}" "shadowbot:Run?{shadowbot_args}"'
                print(f"[DEBUG] executing: {full_cmd}")
                proc = subprocess.Popen(
                    full_cmd,
                    shell=True
                )
                
                return proc.pid, shadowbot_args
                
            except Exception as e:
                return f"Error launching ShadowBot via exe: {e}", ""
        else:
            # 注册表找不到，退回用 URL scheme
            try:
                url = f"shadowbot:Run?{cmd.split('?', 1)[1] if '?' in cmd else ''}"
                print(f"[DEBUG] trying os.startfile({url!r})")
                os.startfile(url)
                return f"Launched via URL scheme: {url}", ""
            except Exception as e:
                return f"Error: ShadowBot not found, URL scheme failed: {e}", ""

    try:
        result = subprocess.run(
            shlex.split(cmd) if sys.platform != "win32" else cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30
        )
        output = result.stderr or result.stdout
        return output.strip() if output.strip() else "(no output)", ""
    except subprocess.TimeoutExpired:
        return "Command timed out", ""
    except Exception as e:
        return f"Error: {str(e)}", ""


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


# ──────────────────────────────────────────────────────
#  WebSocket 线程
# ──────────────────────────────────────────────────────
import threading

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
        # 从配置文件加载客户端ID
        self.client_id = load_client_id()
        self.hostname = os.environ.get("COMPUTERNAME", os.environ.get("HOSTNAME", "unknown"))
        self.client_name = client_name or self.hostname  # 自定义名称，默认为 hostname

    def _start_heartbeat(self):
        """启动心跳定时器"""
        def heartbeat_loop():
            while self._running and self.ws:
                try:
                    time.sleep(30)
                    if self.ws and self.ws.sock and self.ws.sock.connected:
                        self.send({"type": "HEARTBEAT", "clientId": self.client_id, "payload": {}})
                except Exception:
                    break
        self._heartbeat_timer = threading.Thread(target=heartbeat_loop, daemon=True)
        self._heartbeat_timer.start()

    def _start_shadowbot_log_monitor(self):
        # 防止重连时创建多个 monitor 线程
        if hasattr(self, '_sb_timer') and self._sb_timer and self._sb_timer.is_alive():
            return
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
                tasklog_files = find_tasklog_files()
                now = time.time()
                active = [f for f in tasklog_files if now - os.path.getmtime(f) <= 30]
                if active:
                    print(f"[sb monitor] {len(active)} active tasklog files")
                for tlf in active:
                    tlf_size = os.path.getsize(tlf)
                    last_pos = self._tl_read_positions.get(tlf, 0)
                    if tlf_size <= last_pos:
                        continue
                    with open(tlf, 'rb') as f:
                        f.seek(last_pos)
                        new_data = f.read()
                    self._tl_read_positions[tlf] = tlf_size
                    records = parse_tasklog_data(new_data)
                    if records:
                        now_str = datetime.now().strftime("%H:%M:%S")
                        log_texts = [f"[{now_str}] {r['text']}" for r in records]
                        print(f"[sb monitor] sync {len(log_texts)} lines from {os.path.basename(tlf)}")
                        self.send({
                            "type": "LOG_SYNC",
                            "logs": log_texts
                        })
            except Exception as e:
                print(f"[sb monitor] tasklog sync error: {e}")

        def monitor_loop():
            print("[sb monitor] loop started")
            while self._running and self.ws:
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
                            started = any(kw in new_lower for kw in ['task continue', 'new task', 'robot task test started'])
                            ended = any(kw in new_lower for kw in ['task end', 'robot task test closed', 'xbot engine exited'])

                            if started and not self._reported_running:
                                print(f"[sb monitor] task started detected")
                                self._reported_running = True
                                self._reported_idle = False
                                # 新任务开始，重置 tasklog 读取位置
                                self._tl_read_positions = {}
                                self.send({
                                    "type": "ENGINE_STATUS",
                                    "clientId": self.client_id,
                                    "payload": {"status": "running"},
                                })

                            if ended and self._reported_running:
                                print(f"[sb monitor] task ended detected")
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
                    print(f"[sb monitor] error: {e}")

        self._reported_running = False
        self._reported_idle = True
        print("[sb monitor] starting shadowbot log monitor")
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
                self.ws.run_forever(ping_interval=30, ping_timeout=10)
            except Exception as e:
                if not self._running:
                    break
                self._retry_count += 1
                self.retrying.emit(self._retry_count)
                time.sleep(3)

    def _on_open(self, ws):
        self._retry_count = 0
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
        ws.send(json.dumps(register_msg))
        self.connected.emit()
        # 启动心跳和 ShadowBot 日志监控
        self._start_heartbeat()
        self._start_shadowbot_log_monitor()

    def _on_message(self, ws, msg):
        self.message_received.emit(msg)

    def send(self, data):
        if self.ws:
            try:
                self.ws.send(json.dumps(data))
            except:
                pass

    def _on_error(self, ws, error):
        err_str = str(error)
        self.error.emit(err_str)
        # 检测服务器关闭码 (4000/4001/4009)，防止无限重连
        for code_hex in ('\\x0f\\xa0', '\\x0f\\xa1', '\\x0f\\xa9'):
            if code_hex in err_str:
                self._running = False
                return

    def _on_close(self, ws, *args):
        self.disconnected.emit()

    def stop(self):
        self._running = False
        if self.ws:
            self.ws.close()


# ──────────────────────────────────────────────────────
#  .tasklog 二进制文件解析
# ──────────────────────────────────────────────────────
TASKLOG_HEADER_SIZE = 13
TASKLOG_RECORD_TYPE = 0x02


def parse_tasklog_data(data: bytes) -> list:
    records = []
    offset = 0
    while offset + TASKLOG_HEADER_SIZE <= len(data):
        if data[offset] != TASKLOG_RECORD_TYPE:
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
    return files


# ──────────────────────────────────────────────────────
#  ShadowBot 任务等待线程
# ──────────────────────────────────────────────────────
class ShadowBotWaitThread(QThread):
    finished_result = Signal(str, str)  # command_id, result

    def __init__(self, robot_uuid, pid, command_id, ws_thread=None, client_id=''):
        super().__init__()
        self.robot_uuid = robot_uuid
        self.pid = pid
        self.command_id = command_id
        self.ws_thread = ws_thread
        self.client_id = client_id

    def run(self):
        result = wait_for_shadowbot_task_sync(
            self.robot_uuid, self.pid,
            self.ws_thread, self.client_id,
            self.command_id
        )
        self.finished_result.emit(self.command_id, result)


def wait_for_shadowbot_task_sync(robot_uuid, pid, ws_thread=None, client_id='', command_id=''):
    """同步等待 ShadowBot 任务完成，返回详细信息，同时同步 .tasklog 日志"""
    from datetime import datetime
    
    if not robot_uuid:
        return json.dumps({
            "success": False,
            "message": f"ShadowBot launched (pid={pid})",
            "robotName": "-",
            "logSize": "-",
            "lastLog": "-"
        })
    
    # 日志目录
    log_dir = os.path.join(os.environ.get("LOCALAPPDATA", ""), "ShadowBot", "log")
    today = datetime.now().strftime("%Y%m%d")
    log_file = os.path.join(log_dir, f"{today}.log")
    
    print(f"[DEBUG] Waiting for task completion, log_file={log_file}")
    
    # 找到当前日志大小
    last_size = 0
    if os.path.exists(log_file):
        last_size = os.path.getsize(log_file)
    
    # 等待任务结束标识
    max_wait = 600  # 最多等10分钟
    check_interval = 0.5
    
    # 标记和收集信息
    task_started = False
    robot_name = "-"
    last_log = "-"
    current_size = last_size

    # 追踪 .tasklog 文件的读取位置
    tasklog_read_positions = {}  # filepath -> last_size

    # 记录所有已知文件的当前大小，只读取增量
    initial_files = find_tasklog_files()
    for tlf in initial_files:
        try:
            tasklog_read_positions[tlf] = os.path.getsize(tlf)
        except Exception:
            pass

    for _ in range(int(max_wait / check_interval)):
        time.sleep(check_interval)

        # 扫描 .tasklog 文件并同步日志
        if ws_thread and client_id:
            try:
                tasklog_files = find_tasklog_files()
                for tlf in tasklog_files:
                    tlf_size = os.path.getsize(tlf)
                    last_pos = tasklog_read_positions.get(tlf, 0)
                    if tlf_size > last_pos:
                        with open(tlf, 'rb') as f:
                            f.seek(last_pos)
                            new_data = f.read()
                            records = parse_tasklog_data(new_data)
                            if records:
                                now_str = datetime.now().strftime("%H:%M:%S")
                                log_texts = [f"[{now_str}] {r['text']}" for r in records]
                                ws_thread.send({
                                    "type": "LOG_SYNC",
                                    "logs": log_texts
                                })
                        tasklog_read_positions[tlf] = tlf_size
            except Exception:
                pass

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
                        if "task continue" in line.lower() or "new task" in line.lower() or "robot task test started" in line.lower():
                            task_started = True
                            print(f"[DEBUG] Task started: {line.strip()}")
                            # 提取机器人名称
                            import re
                            match = re.search(r'taskName:([^,，]+)', line)
                            if match:
                                robot_name = match.group(1).strip()
                    
                    # 任务结束后续日志（不再要求 robot_uuid，因为 ShadowBot 日志中任务结束后不再打印 appId）
                    if task_started:
                        # 检测任务结束
                        if "task end" in line.lower():
                            print(f"[DEBUG] Task ended: {line.strip()}")
                            # 获取最终日志大小
                            f.seek(0, 2)  # 移动到文件末尾
                            final_size = f.tell()
                            log_size_str = f"{final_size} B" if final_size < 1024 else f"{final_size / 1024:.1f} KB"
                            return json.dumps({
                                "success": True,
                                "message": f"ShadowBot task completed (pid={pid})",
                                "robotName": robot_name,
                                "logSize": log_size_str,
                                "lastLog": last_log
                            })
                        # 检测任务退出
                        if "robot task test closed" in line.lower():
                            print(f"[DEBUG] Task closed: {line.strip()}")
                            f.seek(0, 2)
                            final_size = f.tell()
                            log_size_str = f"{final_size} B" if final_size < 1024 else f"{final_size / 1024:.1f} KB"
                            return json.dumps({
                                "success": True,
                                "message": f"ShadowBot task completed (pid={pid})",
                                "robotName": robot_name,
                                "logSize": log_size_str,
                                "lastLog": last_log
                            })
                        # 检测引擎退出
                        if "xbot engine exited" in line.lower():
                            print(f"[DEBUG] Engine exited: {line.strip()}")
                            f.seek(0, 2)
                            final_size = f.tell()
                            log_size_str = f"{final_size} B" if final_size < 1024 else f"{final_size / 1024:.1f} KB"
                            return json.dumps({
                                "success": True,
                                "message": f"ShadowBot task completed (pid={pid})",
                                "robotName": robot_name,
                                "logSize": log_size_str,
                                "lastLog": last_log
                            })
                
                # 更新文件位置
                last_size = f.tell()
                
        except Exception as e:
            print(f"[DEBUG] Error reading log: {e}")
            continue
    
    return json.dumps({
        "success": False,
        "message": f"ShadowBot launched (pid={pid}) - timeout waiting for completion",
        "robotName": robot_name if task_started else "-",
        "logSize": "-",
        "lastLog": last_log if task_started else "-"
    })


# ──────────────────────────────────────────────────────
#  配置持久化
# ──────────────────────────────────────────────────────
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.config_rebuild.json')

def load_config():
    """加载保存的配置"""
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception:
        pass
    return {}

def save_config(config):
    """保存配置"""
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def load_client_id():
    """从 Windows MachineGuid 获取机器唯一标识"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Cryptography") as key:
            machine_guid, _ = winreg.QueryValueEx(key, "MachineGuid")
            return machine_guid
    except Exception:
        pass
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
    except Exception:
        pass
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

        # 加载保存的配置
        self._saved_config = load_config()

        self._setup_ui()

        if self._saved_config.get('url'):
            QApplication.instance().processEvents()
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
        sep.setStyleSheet(f"background:#2E2E2E; margin:0 16px;")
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
            btn.setCursor(Qt.PointingHandCursor)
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
        saved_url = self._saved_config.get('url', 'ws://127.0.0.1:8000/ws')
        saved_token = self._saved_config.get('token', '')
        saved_name = self._saved_config.get('clientName', '')

        self._url_input = self._field(
            "WebSocket URL", saved_url
        )
        self._tok_input = self._field("Token", saved_token, placeholder="认证令牌（可选）")
        self._name_input = self._field("客户端名称", saved_name, placeholder="输入名称便于服务端区分（留空使用计算机名）")

        fv.addWidget(self._url_input[0])
        fv.addWidget(self._tok_input[0])
        fv.addWidget(self._name_input[0])

        btn_row = QHBoxLayout()
        self._conn_btn = QPushButton("连接")
        self._conn_btn.setFixedSize(80, 30)
        self._conn_btn.setCursor(Qt.PointingHandCursor)
        self._conn_btn.setStyleSheet(self._primary_btn_style())
        self._conn_btn.clicked.connect(self._toggle_connection)
        btn_row.addWidget(self._conn_btn)

        self._reg_btn = QPushButton("Find ShadowBot")
        self._reg_btn.setFixedSize(100, 30)
        self._reg_btn.setCursor(Qt.PointingHandCursor)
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
        clr_btn.setCursor(Qt.PointingHandCursor)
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

    def _field(self, label: str, default: str = "", placeholder: str = ""):
        container = QWidget()
        h = QHBoxLayout(container)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)

        lbl = QLabel(label)
        lbl.setFixedWidth(110)
        lbl.setStyleSheet(f"color:{C_TEXT_S}; font-size:12px;")
        h.addWidget(lbl)

        edit = QLineEdit(default)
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
        if self.is_connected:
            self._do_disconnect()
        else:
            self._do_connect()

    def _do_connect(self):
        url   = self._url_input[1].text().strip()
        token = self._tok_input[1].text().strip()
        client_name = self._name_input[1].text().strip()
        if not url:
            return

        # 自动纠正 scheme
        from urllib.parse import urlparse
        parsed = urlparse(url)
        host = (parsed.hostname or '').lower()
        is_local = host in ('127.0.0.1', 'localhost', '::1')

        if url.startswith('https://'):
            url = url.replace('https://', 'wss://', 1)
        elif url.startswith('http://'):
            url = url.replace('http://', 'ws://', 1)
        elif url.startswith('ws://') and not is_local:
            # 非本地 ws:// 走 nginx 会被 301 到 https，直接升级为 wss://
            p = urlparse(url)
            if not p.port or p.port == 80:
                url = url.replace('ws://', 'wss://', 1)

        # 保存配置（合并已有配置，不覆盖 clientId）
        config = load_config()
        config.update({
            'url': url,
            'token': token,
            'clientName': client_name,
        })
        save_config(config)

        self._conn_btn.setEnabled(False)
        self._conn_btn.setText("连接中…")
        self._log_msg("connecting...")

        self.ws_thread = WebSocketThread(url, token or None, client_name or None)
        self.ws_thread.message_received.connect(self._on_message)
        self.ws_thread.connected.connect(self._on_connected)
        self.ws_thread.disconnected.connect(self._on_disconnected)
        self.ws_thread.error.connect(self._on_error)
        self.ws_thread.retrying.connect(self._on_retrying)
        self.ws_thread.start()

    def _do_disconnect(self):
        if self.ws_thread:
            self.ws_thread.stop()
            self.ws_thread = None
        self._set_connected(False)
        self._log_msg("disconnected.")

    def _on_connected(self):
        url = self._url_input[1].text()
        cid = self.ws_thread.client_id if self.ws_thread else 'unknown'
        self._srv_val.setText(url)
        self._cid_val.setText(cid)
        self._set_connected(True)
        self._log_msg(f"connected  id={cid}")

    def _on_retrying(self, count: int):
        self._conn_btn.setText(f"重连({count})")
        self._sta_val.setText("重连中")
        self._sta_val.setStyleSheet(f"color:{C_TEXT_S}; font-size:12px; font-weight:600;")

    def _on_disconnected(self):
        self._set_connected(False)
        self._log_msg("disconnected.")

    def _on_error(self, err: str):
        self._conn_btn.setEnabled(True)
        self._conn_btn.setText("连接")
        self._log_msg(f"error: {err}")

    def _on_message(self, raw: str):
        try:
            d    = json.loads(raw)
            kind = d.get("type", "")

            # 处理服务器推送的错误
            if kind == "ERROR":
                msg = d.get("message", "未知错误")
                self._log_msg(f"[ERROR] {msg}")
                if "令牌" in msg:
                    self._do_disconnect()
                return

            # 处理 STOP_CLIENT（服务端请求停止任务，模拟 Ctrl+Alt+Q）
            if kind == "STOP_CLIENT":
                self._log_msg("[STOP_CLIENT] sending Ctrl+Alt+Q")
                self._send_ctrl_alt_q()
                return

            # 处理 REQUEST_TOKEN（服务端请求提取本地 ShadowBot token）
            if kind == "REQUEST_TOKEN":
                request_id = d.get("requestId", "")
                token = extract_shadowbot_token()
                self._log_msg(f"[REQUEST_TOKEN] requestId={request_id}, token={'found' if token else 'not found'}")
                if self.ws_thread:
                    self.ws_thread.send({
                        "type": "TOKEN_RESPONSE",
                        "clientId": self.ws_thread.client_id,
                        "requestId": request_id,
                        "payload": {"token": token or ""}
                    })
                return

            # 处理 CMD_START（来自前端调度台，rebuild 协议）
            if kind == "CMD_START":
                data = d.get("data", {})
                app_id = data.get("appId", "")
                params = data.get("params", {})
                command_id = data.get("commandId", "")
                self._log_msg(f"[CMD_START] appId={app_id} params={params} commandId={command_id}")
                if app_id:
                    # 构造完整参数
                    args = [f"robot-uuid={app_id}"]
                    for k, v in params.items():
                        args.append(f"{k}={v}")
                    args_str = "&".join(args)
                    cmd = f"shadowbot:Run?{args_str}"
                    ret = run_command(cmd)

                    # 判断是否为 ShadowBot 命令（返回元组）
                    if isinstance(ret, tuple):
                        pid_or_error, shadowbot_args = ret
                        robot_uuid = extract_robot_uuid(shadowbot_args)

                        if isinstance(pid_or_error, int):
                            # 启动成功，启动后台等待线程
                            self._log_msg(f"ShadowBot launched (pid={pid_or_error}), waiting for task completion...")
                            self.ws_thread._suppress_monitor_sync = True
                            wait_thread = ShadowBotWaitThread(
                                robot_uuid, pid_or_error, command_id,
                                self.ws_thread, self.ws_thread.client_id
                            )
                            wait_thread.finished_result.connect(self._on_shadowbot_finished)
                            wait_thread.start()
                            self._shadowbot_wait_threads = getattr(self, '_shadowbot_wait_threads', [])
                            self._shadowbot_wait_threads.append(wait_thread)
                            return
                        else:
                            # 启动失败
                            self._log_msg(f"[result] {pid_or_error}")
                            if self.ws_thread:
                                self.ws_thread.send({
                                    "type": "CMD_RESULT",
                                    "data": {
                                        "id": command_id,
                                        "success": False,
                                        "output": pid_or_error
                                    }
                                })
                            return
                    else:
                        # 普通命令（不是 ShadowBot）
                        self._log_msg(f"[result] {ret[:200]}..." if len(ret) > 200 else f"[result] {ret}")
                        if self.ws_thread:
                            self.ws_thread.send({
                                "type": "CMD_RESULT",
                                "data": {
                                    "id": command_id,
                                    "success": True,
                                    "output": ret
                                }
                            })
                return

            # 注册成功响应
            if kind == "REGISTERED":
                self._log_msg(f"[REGISTERED] {d.get('message', '')}")
                return

            # 心跳响应
            if kind == "HEARTBEAT_ACK":
                return

            body = d.get("content", raw)

            if kind == "command":
                self._log_msg(f"[command] {body}")
                ret = run_command(body)
                if isinstance(ret, tuple):
                    result = ret[0] if isinstance(ret[0], str) else f"ShadowBot launched (pid={ret[0]})"
                else:
                    result = ret
                self._log_msg(f"[result] {result[:200]}..." if len(result) > 200 else f"[result] {result}")
                if self.ws_thread:
                    self.ws_thread.send({"type": "result", "content": result})
            else:
                self._log_msg(f"[{kind}] {body}" if kind else body)
        except Exception:
            self._log_msg(raw)

    def _on_shadowbot_finished(self, command_id, result):
        self._log_msg(f"[result] {result[:200]}..." if len(result) > 200 else f"[result] {result}")
        # 清理已完成的 wait thread，若全部完成则恢复 monitor_loop 的 tasklog 同步
        threads = getattr(self, '_shadowbot_wait_threads', [])
        self._shadowbot_wait_threads = [t for t in threads if t.isRunning()]
        if not self._shadowbot_wait_threads and self.ws_thread:
            self.ws_thread._suppress_monitor_sync = False
        if self.ws_thread:
            self.ws_thread.send({
                "type": "CMD_RESULT",
                "data": {
                    "id": command_id,
                    "success": True,
                    "output": result
                }
            })

    def _set_connected(self, state: bool):
        self.is_connected = state
        if state:
            self._conn_btn.setText("断开")
            self._conn_btn.setStyleSheet(self._danger_btn_style())
            self._conn_btn.setEnabled(True)
            self._url_input[1].setEnabled(False)
            self._tok_input[1].setEnabled(False)
            self._name_input[1].setEnabled(False)  # 连接时禁用名称输入
            self._sta_val.setText("已连接")
            self._sta_val.setStyleSheet(f"color:{C_GREEN}; font-size:12px; font-weight:600;")
            self._sb_status.setText("● 已连接")
            self._sb_status.setStyleSheet(f"color:{C_GREEN}; font-size:11px; padding:10px 16px;")
        else:
            self._conn_btn.setText("连接")
            self._conn_btn.setStyleSheet(self._primary_btn_style())
            self._conn_btn.setEnabled(True)
            self._url_input[1].setEnabled(True)
            self._tok_input[1].setEnabled(True)
            self._name_input[1].setEnabled(True)
            self._srv_val.setText("—")
            self._cid_val.setText("—")
            self._sta_val.setText("未连接")
            self._sta_val.setStyleSheet(f"color:{C_RED}; font-size:12px; font-weight:600;")
            self._sb_status.setText("● 未连接")
            self._sb_status.setStyleSheet(f"color:{C_RED}; font-size:11px; padding:10px 16px;")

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
            import ctypes
            from ctypes import wintypes

            # 虚拟键码
            VK_CONTROL = 0x11
            VK_MENU = 0x12  # Alt
            VK_Q = 0x51
            KEYEVENTF_KEYUP = 0x0002

            user32 = ctypes.windll.user32
            # 按下 Ctrl+Alt+Q
            user32.keybd_event(VK_CONTROL, 0, 0, 0)
            user32.keybd_event(VK_MENU, 0, 0, 0)
            user32.keybd_event(VK_Q, 0, 0, 0)
            # 释放 Ctrl+Alt+Q
            user32.keybd_event(VK_Q, 0, KEYEVENTF_KEYUP, 0)
            user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
            user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
            self._log_msg("[STOP_CLIENT] Ctrl+Alt+Q sent")
        except Exception as e:
            self._log_msg(f"[STOP_CLIENT] failed to send Ctrl+Alt+Q: {e}")

    def _log_msg(self, msg: str):
        self._log.append(msg)
        sb = self._log.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _clear_log(self):
        self._log.clear()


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