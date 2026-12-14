#!/usr/bin/env python3
"""
Vintage Dossier PRO - Environment Report (Cross-platform Python version)
Replaces env_report.sh for Windows compatibility.
"""

import sys
import os
import subprocess
import platform
import json
import shutil
from pathlib import Path


def run_cmd(cmd, capture=True, timeout=10):
    """Run command and return (exit_code, stdout, stderr)"""
    try:
        result = subprocess.run(cmd, capture_output=capture, text=True, timeout=timeout, shell=True)
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except subprocess.TimeoutExpired:
        return -1, "", "TIMEOUT"
    except Exception as e:
        return -1, "", str(e)


def check_tool(name, version_flag="--version"):
    """Check if tool exists and get version"""
    code, out, err = run_cmd(f"{name} {version_flag}")
    if code == 0:
        # Get first line of output
        version = out.split('\n')[0] if out else err.split('\n')[0]
        return True, version
    return False, "MISSING"


def check_python_lib(lib_name):
    """Check if Python library is importable"""
    try:
        __import__(lib_name)
        return True, "ok"
    except ImportError as e:
        return False, str(e)


def get_gpu_info():
    """Get GPU information"""
    system = platform.system()
    if system == "Windows":
        code, out, err = run_cmd("nvidia-smi -L")
        if code == 0 and out:
            return out.strip()
        # Try WMI for basic GPU info
        code, out, err = run_cmd('wmic path win32_VideoController get name /value')
        if code == 0 and out:
            return out.strip()
    elif system == "Linux":
        code, out, err = run_cmd("nvidia-smi -L")
        if code == 0 and out:
            return out.strip()
        code, out, err = run_cmd("lspci | grep -i vga")
        if code == 0 and out:
            return out.strip()
    elif system == "Darwin":
        code, out, err = run_cmd("system_profiler SPDisplaysDataType")
        if code == 0 and out:
            return out.strip()
    return "No GPU detected or nvidia-smi not available"


def check_network():
    """Check network connectivity to key hosts"""
    hosts = [
        "registry.npmjs.org",
        "pypi.org",
        "raw.githubusercontent.com",
        "github.com"
    ]
    results = {}
    for host in hosts:
        if platform.system() == "Windows":
            # Use PowerShell Test-NetConnection or simple ping
            code, out, err = run_cmd(f"ping -n 1 -w 5000 {host}")
        else:
            code, out, err = run_cmd(f"ping -c 1 -W 5 {host}")
        results[host] = "OK" if code == 0 else "FAIL"
    return results


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else "ENV-REPORT.md"
    
    lines = []
    lines.append(f"# ENV REPORT ({__import__('datetime').datetime.utcnow().isoformat()}Z)")
    
    # System
    lines.append("## System")
    lines.append(f"OS: {platform.platform()}")
    lines.append(f"Python: {platform.python_version()}")
    lines.append(f"Architecture: {platform.machine()}")
    lines.append(f"CPU Cores: {os.cpu_count()}")
    
    # Memory
    try:
        import psutil
        mem = psutil.virtual_memory()
        lines.append(f"RAM: {mem.total / (1024**3):.1f} GB total, {mem.available / (1024**3):.1f} GB available")
    except ImportError:
        lines.append("RAM: psutil not available")
    
    # Disk
    try:
        import psutil
        disk = psutil.disk_usage('.')
        lines.append(f"Disk: {disk.total / (1024**3):.1f} GB total, {disk.free / (1024**3):.1f} GB free")
    except ImportError:
        lines.append("Disk: psutil not available")
    
    # GPU
    lines.append("## GPU")
    lines.append(get_gpu_info())
    
    # Tools
    lines.append("## Tools")
    tools = [
        ("node", "--version"),
        ("npm", "--version"),
        ("ffmpeg", "-version"),
        ("ffprobe", "-version"),
        ("python", "--version"),
        ("pip", "--version"),
        ("git", "--version"),
    ]
    for name, flag in tools:
        found, version = check_tool(name, flag)
        lines.append(f"{name}: {version if found else 'MISSING'}")
    
    # rubberband
    found, version = check_tool("rubberband", "-V")
    lines.append(f"rubberband: {version if found else 'MISSING'}")
    
    # Python libs
    lines.append("## Python Libraries")
    for lib in ["numpy", "PIL", "scipy", "soundfile", "pyloudnorm", "pocketsphinx"]:
        found, msg = check_python_lib(lib)
        lines.append(f"{lib}: {'ok' if found else 'missing - ' + msg}")
    
    # Network
    lines.append("## Network")
    net_results = check_network()
    for host, status in net_results.items():
        lines.append(f"{host} -> {status}")
    
    # Audio tools
    lines.append("## Audio Tools")
    for tool in ["rubberband", "ffmpeg"]:
        found, version = check_tool(tool, "-version" if tool == "ffmpeg" else "-V")
        lines.append(f"{tool}: {version if found else 'MISSING'}")
    
    # Chromium
    lines.append("## Chromium")
    system = platform.system()
    if system == "Windows":
        # Check common Chrome/Edge paths
        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        ]
        found = False
        for p in chrome_paths:
            if os.path.exists(p):
                lines.append(f"Found: {p}")
                found = True
        if not found:
            lines.append("No Chrome/Edge found (Remotion downloads its own if network allows)")
    else:
        # Check for chromium/chrome
        for cmd in ["chromium", "chromium-browser", "google-chrome", "chrome"]:
            found, _ = check_tool(cmd, "--version")
            if found:
                lines.append(f"Found: {cmd}")
                break
        else:
            lines.append("No Chromium found (Remotion downloads its own if network allows)")
    
    # Write report
    report = "\n".join(lines)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(report)


if __name__ == "__main__":
    main()