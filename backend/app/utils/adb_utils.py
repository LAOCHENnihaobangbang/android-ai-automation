import asyncio
import logging

logger = logging.getLogger(__name__)


async def run_adb(*args: str, adb_path: str = "adb") -> tuple[int, str, str]:
    """Run an ADB command and return (returncode, stdout, stderr)."""
    cmd = [adb_path, *args]
    logger.debug("ADB: %s", " ".join(cmd))
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    return proc.returncode or 0, stdout.decode(errors="replace"), stderr.decode(errors="replace")


async def list_adb_devices(adb_path: str = "adb") -> list[dict]:
    """List all connected ADB devices. Returns [{"serial": "...", "state": "device"|"offline"}, ...]."""
    code, stdout, _ = await run_adb("devices", "-l", adb_path=adb_path)
    devices = []
    for line in stdout.strip().split("\n")[1:]:
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) >= 2:
            serial = parts[0]
            state = parts[1]
            props = {}
            for p in parts[2:]:
                if ":" in p:
                    k, v = p.split(":", 1)
                    props[k] = v
            devices.append({"serial": serial, "state": state, **props})
    return devices


async def adb_connect(host: str, adb_path: str = "adb") -> bool:
    """Connect to a remote ADB device."""
    code, stdout, stderr = await run_adb("connect", host, adb_path=adb_path)
    return "connected" in stdout.lower() or "already connected" in stdout.lower()


async def adb_disconnect(host: str, adb_path: str = "adb") -> bool:
    code, stdout, _ = await run_adb("disconnect", host, adb_path=adb_path)
    return code == 0


async def adb_screenshot(serial: str, output_path: str, adb_path: str = "adb") -> bool:
    """Take a screenshot and pull it to output_path."""
    code, _, stderr = await run_adb("-s", serial, "shell", "screencap", "-p", "/sdcard/screen.png", adb_path=adb_path)
    if code != 0:
        logger.error("screencap failed: %s", stderr)
        return False
    code, _, stderr = await run_adb("-s", serial, "pull", "/sdcard/screen.png", output_path, adb_path=adb_path)
    return code == 0


async def adb_install_apk(serial: str, apk_path: str, adb_path: str = "adb") -> bool:
    code, stdout, _ = await run_adb("-s", serial, "install", "-r", apk_path, adb_path=adb_path)
    return "Success" in stdout
