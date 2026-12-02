"""
Watchdog de auto-recuperação para o Beer_promo Bot.
Garante instância única (via Mutex do Windows), redireciona logs e reinicia o bot.py em caso de queda.
"""
import ctypes
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
BOT_SCRIPT = BASE_DIR / "bot.py"
LOGS_DIR = BASE_DIR / "logs"
WATCHDOG_LOG = LOGS_DIR / "watchdog.log"
BOT_LOG = LOGS_DIR / "bot.log"
MAX_LOG_BYTES = 5 * 1024 * 1024  # 5 MB
ERROR_ALREADY_EXISTS = 183


def log_watchdog(message: str) -> None:
    """Registra eventos do watchdog com timestamp em logs/watchdog.log."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {message}\n"
    with open(WATCHDOG_LOG, "a", encoding="utf-8") as f:
        f.write(line)
    print(line, end="", flush=True)


def rotate_log_if_needed(log_path: Path) -> None:
    """Mantém o arquivo de log sob controle rotacionando para .bak quando exceder MAX_LOG_BYTES."""
    if log_path.exists() and log_path.stat().st_size > MAX_LOG_BYTES:
        backup = log_path.with_suffix(".log.bak")
        if backup.exists():
            backup.unlink()
        log_path.rename(backup)


def acquire_single_instance_mutex(name: str = "Local\\BeerPromoWatchdogMutex"):
    """Adquire um Mutex nomeado no Windows para evitar múltiplas instâncias simultâneas."""
    if not sys.platform.startswith("win"):
        return True
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, name)
    if not handle:
        return None
    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return None
    return handle


def is_bot_already_running() -> bool:
    """Verifica via WMI/PowerShell se já existe outro processo python executando bot.py neste projeto."""
    if not sys.platform.startswith("win"):
        return False
    try:
        cmd = [
            "powershell",
            "-NoProfile",
            "-Command",
            "Get-CimInstance Win32_Process -Filter \"name LIKE 'python%.exe'\" | "
            "Where-Object { $_.CommandLine -match 'Beer_promo.*bot\\.py|bot\\.py' -and $_.CommandLine -notmatch 'watchdog\\.py' } | "
            "Measure-Object | Select-Object -ExpandProperty Count"
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
        count = int((res.stdout or "0").strip() or "0")
        return count > 0
    except Exception:
        return False


def build_child_env() -> dict:
    """Prepara variáveis de ambiente para o processo filho (UTF-8 + MinGit no PATH)."""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    local_app = env.get("LOCALAPPDATA", "")
    if local_app:
        mingit_cmd = os.path.join(local_app, "Programs", "MinGit", "cmd")
        if os.path.isdir(mingit_cmd) and mingit_cmd not in env.get("PATH", ""):
            env["PATH"] = f"{env.get('PATH', '')};{mingit_cmd}"
    return env


def resolve_python_executable() -> str:
    """Usa python.exe (com CREATE_NO_WINDOW) para garantir stdout/stderr confiáveis em logs."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        console_exe = exe.with_name("python.exe")
        if console_exe.exists():
            return str(console_exe)
    return str(exe)


def run_watchdog() -> int:
    """Loop principal do watchdog: inicia bot.py e reinicia automaticamente após falhas."""
    mutex = acquire_single_instance_mutex()
    if mutex is None:
        log_watchdog("Outra instância do watchdog já está em execução. Encerrando.")
        return 0

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_watchdog(f"Watchdog iniciado em {BASE_DIR} (PID={os.getpid()}).")

    if is_bot_already_running():
        log_watchdog("Detectado bot.py já em execução fora do watchdog; aguardando 10s antes de assumir.")
        while is_bot_already_running():
            time.sleep(10)

    backoff = 10
    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0
    python_exe = resolve_python_executable()

    while True:
        rotate_log_if_needed(BOT_LOG)
        rotate_log_if_needed(WATCHDOG_LOG)

        started_at = time.time()
        log_watchdog("Iniciando bot.py...")

        with open(BOT_LOG, "a", encoding="utf-8") as bot_log_file:
            proc = subprocess.Popen(
                [python_exe, "-u", str(BOT_SCRIPT)],
                cwd=str(BASE_DIR),
                env=build_child_env(),
                stdout=bot_log_file,
                stderr=subprocess.STDOUT,
                creationflags=creationflags,
            )
            exit_code = proc.wait()

        uptime = time.time() - started_at
        if uptime >= 60:
            backoff = 10
        else:
            backoff = min(backoff * 2, 60)

        log_watchdog(
            f"bot.py encerrou com código {exit_code} após {uptime:.1f}s. Reiniciando em {backoff}s..."
        )
        time.sleep(backoff)


if __name__ == "__main__":
    raise SystemExit(run_watchdog())
