"""Create a fresh, separate SIEMulator Compose project from this checkout.

Run: python3 create-isolated-lab.py
The generated live-lab directory is private and excluded from Git.
"""

from pathlib import Path
import argparse
import json
import re
import secrets
import shutil
import socket

import yaml


ROOT = Path(__file__).resolve().parent
PORTS = {
    "8000": "28000", "8088": "28088", "8089": "28089", "9997": "29997", "5514": "25514",
    "11435": "21435", "3456": "23456", "8090": "28090",
    "4001": "24001", "3000": "23000", "3001": "23001",
}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="live-lab", help="new directory under this repository")
    parser.add_argument("--project", default="siemulator-live", help="unique Docker Compose project name")
    parser.add_argument("--port-offset", type=int, default=0, help="add to the isolated host ports")
    parser.add_argument("--accept-splunk-terms", action="store_true", help="record explicit acceptance of the current Splunk General Terms")
    args = parser.parse_args()
    dest = (ROOT / args.output).resolve()
    if dest.parent != ROOT or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", args.project):
        parser.error("output must be a direct child of the repository and project must be a valid Compose name")
    ports = {old: str(int(new) + args.port_offset) for old, new in PORTS.items()}
    if any(not (1024 <= int(port) <= 65535) for port in ports.values()):
        parser.error("port offset produces a host port outside 1024..65535")
    for container_port, host_port in ports.items():
        protocol = socket.SOCK_DGRAM if container_port == "5514" else socket.SOCK_STREAM
        with socket.socket(socket.AF_INET, protocol) as probe:
            try:
                probe.bind(("127.0.0.1", int(host_port)))
            except OSError as exc:
                parser.error(f"host port {host_port} is unavailable: {exc}")
    if dest.exists():
        raise SystemExit(f"Refusing to replace existing lab: {dest}")
    dest.mkdir()
    (dest / "logs").mkdir()
    shutil.copytree(ROOT / "splunk-uf-configs", dest / "splunk-uf-configs")
    shutil.copytree(ROOT / "bifrost", dest / "bifrost", ignore=shutil.ignore_patterns("*.db*", "__pycache__"))
    shutil.copytree(ROOT / "litellm", dest / "litellm", ignore=shutil.ignore_patterns("__pycache__"))
    for path in ROOT.iterdir():
        if path.is_file() and path.suffix in {".yaml", ".spl", ".tgz", ".js"}:
            shutil.copy2(path, dest / path.name)
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    compose["name"] = args.project
    for name, service in compose["services"].items():
        service.pop("container_name", None)
        service.pop("hostname", None)
        service["ports"] = [
            port.replace("127.0.0.1:" + old + ":", "127.0.0.1:" + new + ":", 1)
            for port in service.get("ports", [])
            for old, new in [next(((o, n) for o, n in ports.items() if port.startswith("127.0.0.1:" + o + ":")), ("", ""))]
        ]
    (dest / "docker-compose.yml").write_text(yaml.safe_dump(compose, sort_keys=False), encoding="utf-8")

    credentials = {
        "SPLUNK_PASSWORD": "P1!" + secrets.token_hex(16),
        "SPLUNK_HEC_TOKEN": secrets.token_hex(16),
        "LITELLM_MASTER_KEY": "sk-" + secrets.token_hex(16),
        "WEBUI_SECRET_KEY": secrets.token_hex(32),
        "BIFROST_VIRTUAL_KEY": "sk-bf-" + secrets.token_hex(24),
    }
    if args.accept_splunk_terms:
        credentials["SPLUNK_GENERAL_TERMS"] = "--accept-sgt-current-at-splunk-com"
    (dest / ".env").touch(mode=0o600)
    (dest / ".env").write_text("".join(f"{key}={value}\n" for key, value in credentials.items()), encoding="utf-8")
    manifest = {"project": args.project, "ports": ports, "source": str(ROOT)}
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Created {dest} with fresh credentials, volumes, and ports.")


if __name__ == "__main__":
    main()
