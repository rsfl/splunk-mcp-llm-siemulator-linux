"""Local Splunk 10 and TA acceptance checks for an isolated SIEMulator lab.

Usage: python tests/live_splunk10.py live-lab-splunk10
Run after seed_mcp.py. Sends one real request through the MCP proxy.
"""

import base64
import json
from pathlib import Path
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


lab = Path(sys.argv[1]).resolve()
manifest = json.loads((lab / "manifest.json").read_text(encoding="utf-8"))
settings = dict(line.split("=", 1) for line in (lab / ".env").read_text(encoding="utf-8").splitlines() if "=" in line)
base = f"https://127.0.0.1:{manifest['ports']['8089']}"
auth = base64.b64encode(f"admin:{settings['SPLUNK_PASSWORD']}".encode()).decode()
tls = ssl._create_unverified_context()


def request(path, data=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(
        base + path,
        data=body,
        headers={"Authorization": "Basic " + auth},
    )
    with urllib.request.urlopen(req, context=tls, timeout=60) as response:
        return json.load(response)


def search(spl):
    return request("/services/search/jobs?output_mode=json", {
        "search": "search " + spl,
        "earliest_time": "-1h",
        "latest_time": "now",
        "exec_mode": "oneshot",
        "output_mode": "json",
    })["results"]


version = request("/services/server/info?output_mode=json")["entry"][0]["content"]["version"]
assert version.startswith("10.6.2"), version
print("Splunk version:", version)

for name, expected in (
    ("TA-ollama-releasev1", "0.1.6"),
    ("TA-mcp-jsonrpc", "0.1.4"),
    ("TA-llmgateway", "0.3.8"),
    ("siemulator_lab", "1.0.0"),
):
    app = request(f"/services/apps/local/{name}?output_mode=json")["entry"][0]["content"]
    assert app["version"] == expected, (name, app.get("version"))
    print(f"{name}: {expected}")

indexes = request("/services/data/indexes?count=0&output_mode=json")["entry"]
names = {entry["name"] for entry in indexes}
assert {"llm", "mcp", "llmgateway", "agent"} <= names, names
print("Indexes: llm, mcp, llmgateway, agent")

macro = search("`ollama_index` sourcetype=ollama:server | head 1 | table index")
assert macro and macro[0]["index"] == "llm", ("ollama_index macro does not resolve to index=llm", macro)
print("ollama_index macro resolves to index=llm")

# Real path: client -> mcp-logger.js -> log file -> Universal Forwarder -> Splunk
probe = "siemulator-uf-" + str(time.time_ns())
body = json.dumps({"jsonrpc": "2.0", "id": 991, "method": "tools/call",
                   "params": {"name": "read_file", "arguments": {"path": "/tmp/" + probe}}}).encode()
req = urllib.request.Request(f"http://127.0.0.1:{manifest['ports']['3456']}/mcp", data=body,
                             headers={"Content-Type": "application/json"})
try:
    urllib.request.urlopen(req, timeout=30).close()
except urllib.error.HTTPError as exc:
    assert exc.code != 502, "The proxy cannot reach ollama-mcp"
for attempt in range(30):
    rows = search(f'index=mcp sourcetype=mcp:jsonrpc "{probe}" direction=request | head 1 '
                  '| table source host method mcp.tool_name mcp.file_path mcp.message_type')
    if rows:
        break
    time.sleep(2)
assert rows and rows[0].get("mcp.tool_name") == "read_file", ("forwarded MCP event lacks TA fields", rows)
assert rows[0]["mcp.file_path"] == "/tmp/" + probe, ("duplicate or wrong field values", rows)
print("MCP via Universal Forwarder:", rows[0])

mcp = search("index=mcp source=ollama-mcp-server sourcetype=mcp:jsonrpc | stats count as n")
assert int(mcp[0]["n"]) >= 12, mcp
print("MCP JSON-RPC events:", mcp[0]["n"])

fields = search('index=mcp source=ollama-mcp-server method="tools/call" | head 1 | table method mcp.tool_name mcp.tool_action mcp.message_type')
assert fields and fields[0].get("mcp.tool_name") and fields[0].get("mcp.tool_action"), fields
print("MCP TA field extraction:", fields[0])

server = search('index=llm sourcetype=ollama:server http_method=POST | head 1 | table http_method uri_path response_time_ms duration')
assert server and server[0].get("http_method") and server[0].get("uri_path"), server
print("Ollama server TA fields:", server[0])

marker = "siemulator-ollama-ta-" + str(time.time_ns())
for sourcetype, event in (
    ("ollama:prompts", {"model": "llama3.2", "prompt": marker, "response": "local test response"}),
    ("ollama:api", {"model": "llama3.2", "operation": marker}),
):
    payload = json.dumps({"index": "llm", "sourcetype": sourcetype, "time": time.time(), "event": event}).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{manifest['ports']['8088']}/services/collector/event",
        data=payload,
        headers={"Authorization": "Splunk " + settings["SPLUNK_HEC_TOKEN"], "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        assert json.load(response)["code"] == 0

for sourcetype, field in (("ollama:prompts", "prompt"), ("ollama:api", "operation")):
    for attempt in range(12):
        rows = search(f'index=llm sourcetype="{sourcetype}" "{marker}" | head 1 | table {field} model')
        if rows and rows[0].get(field) == marker and rows[0].get("model") == "llama3.2":
            break
        time.sleep(2)
    else:
        raise AssertionError((sourcetype, rows))
    print(f"{sourcetype}: searchable JSON fields")

print("PASS: local Splunk 10.6.2 runtime, three TA versions/indexes, HEC/search, MCP and Ollama TA fields")
