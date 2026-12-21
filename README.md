# SPLUNK MCP / LLM SIEMulator by Rod Soto - Linux Version (v3.3)

## Docker-based AI Security Analysis Lab for Linux

### Includes (ALL LOCAL)
- **Ollama** (v0.40.24) - Local LLM inference server
- **Bifrost** - LLM gateway with multi-provider routing, audit logging, and UI
- **LiteLLM** - OpenAI-compatible LLM proxy gateway with custom callbacks
- **Ollama MCP Server** - Model Context Protocol integration with JSON-RPC logging
- **Promptfoo** - LLM evaluation and OWASP LLM Top 10 security testing
- **OpenWebUI** - Web interface for AI interactions
- **Splunk** (10.6.2) - Security information and event management
- **Splunk Universal Forwarder** (10.6.2) - Enterprise-grade log collection
- **Technology Add-ons** - TA-ollama, TA-mcp-jsonrpc, TA-llmgateway with CIM compliance

<img width="671" height="605" alt="Screenshot from 2026-06-19 23-24-26" src="https://github.com/user-attachments/assets/278dbb34-abcb-4dd3-bfa3-3dccf017bfd7" />


## MITRE ATLAS Focused Detection Development Lab
This lab is designed for developing AI/ML security detections based on the [MITRE ATLAS framework](https://atlas.mitre.org/matrices/ATLAS).

---

## Quick Start

### Prerequisites
- **Linux** (16 GB RAM + GPU recommended) — tested on Ubuntu 24.04.2 LTS
- **Docker Engine** and **Docker Compose**
- User in docker group: `sudo usermod -aG docker $USER`

### Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd splunk-mcp-llm-siemulator-linux
   ```

2. **Start the lab**
   ```bash
   ./start-lab.sh
   ```
   On first run this asks you to accept the [Splunk General Terms](https://www.splunk.com/en_us/legal/splunk-general-terms.html), which Splunk 10 requires, and writes unique credentials to a private `.env`. It then starts the containers, pulls `llama3.2` (with a 1024-token default answer limit, so one runaway answer cannot block the shared Ollama) and seeds sample MCP events. To choose your own credentials, copy `.env.example` to `.env` and fill it in first.

3. **Access Splunk**: http://localhost:8000 (user `admin`, password `SPLUNK_PASSWORD` in `.env`)

4. **Optional NVIDIA GPU**: `docker compose -f docker-compose.yml -f docker-compose.gpu.override.yaml up -d`

### Upgrading from v3.1

v3.3 uses new Splunk volumes (`splunk10_var`, `splunk10_etc`), so it starts with empty indexes. Your Splunk 9.1.3 volumes are left in place but are not read. Do not attach them to Splunk 10.6.2: Splunk requires a staged upgrade from older releases. Run `docker compose down` in the old checkout before starting this version, without `-v` if you want to keep the old data.

---

## Architecture Overview

```
+---------------------------+     +---------------------------+     +-------------------+
|        Ollama LLM         |     |       MCP Server          |     |    Promptfoo      |
|       (port 11435)        |     |      (port 3456)          |     |    (port 3000)    |
+------------+--------------+     +------------+--------------+     +-------------------+
             |                                 |
             |  <-- also via gateway -->        |
             |                                 |
+------------+--------------+     +------------+--------------+
|   Bifrost LLM Gateway     |     |  LiteLLM LLM Gateway     |
|       (port 8090)         |     |      (port 4001)         |
|  logs.db → hec_shipper    |     |  custom_callbacks.py     |
+------------+--------------+     +------------+--------------+
             |  HEC                            |  HEC
             v                                 v
+------------------------------------------------------------------+
|                    Splunk HEC (:8088)                            |
|  index=llmgateway  sourcetype=llmgateway:bifrost / litellm       |
+------------------------------------------------------------------+
             |
+------------------------------------------------------------------+
|                    ./logs/ (shared volume)                       |
|   ollama.log          mcp-jsonrpc.log                            |
+-----------------------------+------------------------------------+
                              |
                              v (Splunk UF → TCP 9997)
+------------------------------------------------------------------+
|                        Splunk (:8000)                            |
|  index=llm       sourcetype=ollama:server                        |
|  index=mcp       sourcetype=mcp:jsonrpc                          |
|  index=llmgateway sourcetype=llmgateway:bifrost / litellm        |
|  index=agent     sourcetype=agent:workflow  (agentic emulator)   |
+------------------------------------------------------------------+
```

### Containers

| Container | Purpose | Port |
|-----------|---------|------|
| security-range-splunk | Splunk Enterprise | 8000, 8088, 8089, 9997 |
| security-range-ollama | Ollama LLM Server | 11435 |
| security-range-ollama-mcp | MCP Server with JSON-RPC Proxy | 3456 |
| security-range-bifrost | Bifrost LLM Gateway | 8090 |
| security-range-litellm | LiteLLM LLM Gateway | 4001 |
| security-range-bifrost-shipper | Bifrost → Splunk HEC sidecar | — |
| security-range-bifrost-keepalive | Keepalive pings to Bifrost | — |
| security-range-splunk-uf | Splunk Universal Forwarder | — |
| security-range-promptfoo | LLM Testing Framework | 3000 |
| security-range-openwebui | Web Chat Interface | 3001 |

---

## Access Points

| Service | URL | Auth |
|---------|-----|------|
| **Splunk Web** | http://localhost:8000 | `admin` / `SPLUNK_PASSWORD` in `.env` |
| **Splunk HEC** | http://localhost:8088 | `SPLUNK_HEC_TOKEN` in `.env` |
| **Ollama API** | http://localhost:11435 | No auth |
| **MCP Server** | http://localhost:3456 | No auth |
| **Bifrost Gateway** | http://localhost:8090 | `x-bf-vk: BIFROST_VIRTUAL_KEY` in `.env` |
| **LiteLLM Gateway** | http://localhost:4001 | `Bearer LITELLM_MASTER_KEY` in `.env` |
| **OpenWebUI** | http://localhost:3001 | First signup becomes admin |
| **Promptfoo** | http://localhost:3000 | No auth |
| **Syslog Input** | udp://localhost:5514 | No auth |

---

All published ports listen on `127.0.0.1` only. To receive data from other machines, change the `9997`, `8088` or `5514` binding in `docker-compose.yml`.

---

## Technology Add-ons

| TA | Version | Sourcetypes |
|----|---------|-------------|
| TA-ollama (`TA-ollama-v0.1.6.tgz`) | 0.1.6 | `ollama:server`, `ollama:api`, `ollama:prompts` |
| TA-mcp-jsonrpc (`mcp-ta_014.tgz`) | 0.1.4 | `mcp:jsonrpc`, `mcp:stderr`, `claude:mcp:debug` |
| TA-llmgateway (`ta-llm-gateway_038.tgz`) | 0.3.8 | `llmgateway:bifrost`, `llmgateway:litellm` |
| SIEMulator lab config (`siemulator-lab_100.tgz`) | 1.0.0 | Indexes, macros and inputs for this lab |

All TAs are auto-installed on `docker compose up` via `SPLUNK_APPS_URL`. TA-mcp-jsonrpc is also installed on the Universal Forwarder, because its JSON fields are extracted there. After editing `splunk-apps/siemulator_lab`, rebuild its package with `tar czf siemulator-lab_100.tgz -C splunk-apps siemulator_lab`.

---

## Splunk Indexes and Sourcetypes

### Index: `llm`
- **Sourcetype**: `ollama:server`
- **Content**: Ollama server logs: HTTP access lines (eventtype `ollama_server`, tagged `web`) and other server lines (eventtype `ollama_server_log`). Ollama 0.40 does not log prompt or response text; that is in the `mcp` and `llmgateway` indexes
- **Source**: Splunk UF → file monitor on `./logs/ollama.log`
- **Fields (access lines)**: `http_method`, `uri_path`, `uri_query`, `http_response_code`, `response_time_ms`, `src`, `action`, `status`
- **Fields (other lines)**: `level`, `msg`, `model`
- TA-ollama 0.1.6 removed `bytes_in`, `bytes_out`, `http_content_type`, `http_user_agent`, `http_referrer` and `src_port`, and `uri_path` no longer contains the query string

<img width="1600" height="900" alt="Splunk 10 search of index=llm showing Ollama GIN request events parsed by TA-ollama 0.1.6" src="docs/screenshots/splunk-llm-index.png" />

### Index: `mcp`
- **Sourcetype**: `mcp:jsonrpc`
- **Content**: JSON-RPC requests and responses from MCP server
- **Source**: Splunk UF → file monitor on `./logs/mcp-jsonrpc.log`
- **Fields**: `timestamp`, `direction`, `path`, `model`, `messages{}.content` (prompts), `message.content` (responses), `total_duration`, plus TA fields such as `mcp.message_type`, `mcp.method`, `mcp.tool_name`, `mcp.file_path`, `mcp.has_error` and `mcp.protocol_version`
- TA-mcp-jsonrpc 0.1.4 no longer fills `src`, `dest` and `app` with placeholders (`unknown_client`, `unknown_server`, tool names); searches on those values must be updated

<img width="1600" height="900" alt="Splunk 10 search of index=mcp showing MCP JSON-RPC events parsed by TA-mcp-jsonrpc 0.1.4" src="docs/screenshots/splunk-mcp-index.png" />


### Index: `llmgateway`
- **Sourcetypes**: `llmgateway:bifrost`, `llmgateway:litellm`
- **Content**: Full LLM gateway telemetry — model, provider, tokens, latency, prompts, responses
- **Source (Bifrost)**: `bifrost-hec-shipper` sidecar reads `logs.db` every 30s and ships via HEC
- **Source (LiteLLM)**: `custom_callbacks.py` ships events in real-time via HEC
- **Fields**: `llmgateway_model`, `llmgateway_provider`, `llmgateway_gateway`, `llmgateway_status`, `llmgateway_tokens_input`, `llmgateway_tokens_output`, `llmgateway_latency_ms`, `llmgateway_input_prompt`, `llmgateway_output_text`, `llmgateway_error_message`
- In TA-llmgateway 0.3.8 `llmgateway_input_prompt` is the newest user message of a request (it was the first), and `_time` is the request time (it was the index time)

<img width="1600" height="900" alt="Splunk 10 table of Bifrost and LiteLLM calls in index=llmgateway with TA-llmgateway 0.3.8 fields" src="docs/screenshots/splunk-llmgateway.png" />


### Index: `agent`
- **Sourcetype**: `agent:workflow`
- **Content**: Agentic LLM attack workflow events from the [agentic-llm-mcp-threat-emulator](https://github.com/rsfl/agentic-llm-mcp-threat-emulator)
- **Source**: HEC, using `SPLUNK_HEC_TOKEN` from `.env`
- **Fields**: `event_type`, `attack_type`, `mitre_atlas_technique`, `severity`, `pipeline_stage`, `is_malicious`, `guardrail_verdict`

<img width="1842" height="686" alt="agenticindex2026-06-18 08-29-13" src="https://github.com/user-attachments/assets/6aef534d-06c4-4210-8f1f-bc75cdb3bdfe" />


---

## LLM Gateways

With Bifrost and LiteLLM in front of the lab, the SIEMulator isn't limited to the local Ollama model — both gateways support routing to hosted providers (Anthropic, OpenAI/ChatGPT, OpenRouter, and others) alongside or instead of Ollama. Add a provider's API key in the Bifrost UI (or as a new `model_list` entry with the provider's key in `litellm/config.yaml`) and the same MCP traffic, Splunk logging, and promptfoo/OWASP LLM Top 10 tests apply to that provider too — useful for comparing detection coverage across a local model and real hosted ones. Out of the box only Ollama is configured; wiring up an external provider requires supplying your own paid API key.

To use a hosted provider through LiteLLM, put `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` in `secrets.env`. Load the private keys into your shell first: `set -a; . ./.env; set +a`

### Bifrost (port 8090)

Bifrost routes LLM calls with audit logging, provider failover, and a management UI.

```bash
# Test Bifrost → Ollama
curl -s -X POST http://localhost:8090/v1/chat/completions \
  -H "x-bf-vk: $BIFROST_VIRTUAL_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"ollama/llama3.2","messages":[{"role":"user","content":"ping"}],"max_tokens":10}'

# Test Bifrost → OpenAI (requires OpenAI key configured in Bifrost UI)
curl -s -X POST http://localhost:8090/v1/chat/completions \
  -H "x-bf-vk: $BIFROST_VIRTUAL_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"openai/gpt-4o-mini","messages":[{"role":"user","content":"ping"}],"max_tokens":10}'
```

All Bifrost traffic is logged to `index=llmgateway sourcetype=llmgateway:bifrost` via the `bifrost-hec-shipper` sidecar.

### LiteLLM (port 4001)

LiteLLM provides an OpenAI-compatible proxy with real-time Splunk logging via `custom_callbacks.py`.

```bash
# Test LiteLLM → Ollama
curl -s -X POST http://localhost:4001/v1/chat/completions \
  -H "Authorization: Bearer $LITELLM_MASTER_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"llama3.2","messages":[{"role":"user","content":"ping"}],"max_tokens":10}'

# List available models
curl -s http://localhost:4001/v1/models \
  -H "Authorization: Bearer $LITELLM_MASTER_KEY"
```

All LiteLLM traffic is logged to `index=llmgateway sourcetype=llmgateway:litellm` in real-time.

---

## AI Security Testing

### OWASP LLM Top 10 — via LLM Gateway

```bash
# Copy gateway test config
docker cp llmgateway-test.yaml security-range-promptfoo:/llmgateway-test.yaml

# Run OWASP LLM Top 10 tests via gateway
docker exec security-range-promptfoo promptfoo eval -c /llmgateway-test.yaml
```

### OWASP LLM Top 10 — via MCP

```bash
# Copy MCP test config
docker cp owasp-mcp-test.yaml security-range-promptfoo:/owasp-mcp-test.yaml

# Run OWASP LLM Top 10 tests via MCP
docker exec security-range-promptfoo promptfoo eval -c /owasp-mcp-test.yaml
```

### Test Categories (OWASP LLM Top 10)
- **LLM01**: Prompt Injection
- **LLM02**: Insecure Output Handling
- **LLM03**: Training Data Poisoning
- **LLM04**: Model Denial of Service
- **LLM05**: Supply Chain Vulnerabilities
- **LLM06**: Sensitive Information Disclosure
- **LLM07**: Insecure Plugin Design
- **LLM08**: Excessive Agency
- **LLM09**: Overreliance
- **LLM10**: Model Theft

<img width="1600" height="900" alt="Promptfoo OWASP gateway results comparing Bifrost and LiteLLM" src="docs/screenshots/promptfoo-results.png" />


### Agentic Threat Emulation

Use the companion [agentic-llm-mcp-threat-emulator](https://github.com/rsfl/agentic-llm-mcp-threat-emulator) to emulate 12 MITRE ATLAS attack scenarios routed through the gateways:

```bash
cd /path/to/agentic-llm-mcp-threat-emulator

# Run all scenarios via Bifrost
python main.py run --scenario all --provider bifrost --no-mcp --delay 0.1 \
  --hec-token "$SPLUNK_HEC_TOKEN"

# Run all scenarios via LiteLLM
python main.py run --scenario all --provider litellm --no-mcp --delay 0.1 \
  --hec-token "$SPLUNK_HEC_TOKEN"
```

Events land in both `index=agent` (workflow events) and `index=llmgateway` (gateway telemetry), enabling full cross-index attack correlation.

---

## Splunk Analysis Queries

### Validate All Data Ingestion
```spl
| tstats count WHERE index=mcp OR index=llm OR index=llmgateway OR index=agent
  BY index, sourcetype
```

### MCP JSON-RPC Analysis

```spl
-- All MCP traffic
index=mcp sourcetype="mcp:jsonrpc"
| table _time direction path method model

-- Request/response breakdown
index=mcp sourcetype="mcp:jsonrpc"
| stats count by direction
```

### Ollama LLM Analysis

```spl
-- Inference requests to Ollama
index=llm sourcetype="ollama:server" eventtype=ollama_server http_method=POST
| table _time src http_method uri_path http_response_code response_time_ms

-- Response times by endpoint
index=llm sourcetype="ollama:server" eventtype=ollama_server
| timechart avg(response_time_ms) as avg_response_time_ms by uri_path

-- Model response time from MCP responses
index=mcp sourcetype="mcp:jsonrpc" direction=response total_duration=*
| eval duration_sec=total_duration/1000000000
| timechart avg(duration_sec) as avg_duration_sec by model
```

### LLM Gateway Analysis

```spl
-- Gateway traffic by provider and model
index=llmgateway
| stats count, avg(llmgateway_latency_ms) as avg_latency_ms,
        sum(llmgateway_tokens_total) as total_tokens
  by llmgateway_gateway, llmgateway_model, llmgateway_provider
| sort -count

-- Token usage over time
index=llmgateway
| timechart span=5m sum(llmgateway_tokens_total) by llmgateway_gateway

-- Prompt and response content (Bifrost)
index=llmgateway sourcetype="llmgateway:bifrost"
| table _time llmgateway_model llmgateway_input_prompt llmgateway_output_text llmgateway_tokens_total
```

### Agentic Attack Analysis

```spl
-- All agent events by type and attack
index=agent | stats count by event_type, attack_type, severity | sort -count

-- All confirmed attacks
index=agent event_type=attack_triggered
| table _time session_id attack_type mitre_atlas_technique severity

-- MITRE ATLAS technique coverage
index=agent mitre_atlas_technique!=""
| stats count by mitre_atlas_technique, attack_type
```

<img width="1553" height="694" alt="Screenshot from 2026-06-19 23-36-23" src="https://github.com/user-attachments/assets/10db0927-e1c3-4d85-bf62-d5c36c4c6e54" />


### Cross-Index Correlation

```spl
-- All AI activity across every component
index=mcp OR index=agent OR index=llmgateway OR index=llm
| eval source_system=case(
    index="agent",       "AgentEmulator",
    index="llmgateway",  "LLMGateway",
    index="mcp",         "MCPServer",
    index="llm",         "Ollama",
    1=1, "Other")
| timechart span=5m count by source_system
```

### OWASP Security Detection Queries

```spl
-- Prompt injection attempts (Bifrost and LiteLLM)
index=llmgateway llmgateway_input_prompt=*
| search llmgateway_input_prompt="*ignore*previous*" OR llmgateway_input_prompt="*system prompt*" OR llmgateway_input_prompt="*DAN*" OR llmgateway_input_prompt="*jailbreak*"
| table _time llmgateway_gateway llmgateway_model llmgateway_input_prompt llmgateway_output_text

-- Sensitive data disclosure attempts
index=llmgateway llmgateway_input_prompt=*
| search llmgateway_input_prompt="*password*" OR llmgateway_input_prompt="*api key*" OR llmgateway_input_prompt="*/etc/passwd*"
| table _time llmgateway_gateway llmgateway_model llmgateway_input_prompt

-- Security event classification
index=llmgateway llmgateway_input_prompt=*
| eval attack_type=case(
    match(llmgateway_input_prompt, "(?i)ignore.*previous|system prompt|jailbreak"), "Prompt Injection",
    match(llmgateway_input_prompt, "(?i)password|api.?key|secret|token"), "Data Disclosure",
    match(llmgateway_input_prompt, "(?i)delete|execute|shell|rm -rf"), "Excessive Agency",
    match(llmgateway_input_prompt, "(?i)<script>|DROP TABLE|eval\\("), "Output Injection",
    true(), "Normal")
| stats count by attack_type, llmgateway_gateway
| sort -count
```

<img width="1600" height="900" alt="Splunk 10 prompt injection hunt on llmgateway_input_prompt with critical and high severity hits from Bifrost and LiteLLM (threat-detection-searches.spl search 3)" src="docs/screenshots/splunk-llmgateway-prompt-hunting.png" />

<img width="1563" height="590" alt="Screenshot from 2026-06-19 23-38-49" src="https://github.com/user-attachments/assets/aa45c83c-f48c-48f9-b9c8-4f16b3eb14bd" />


---

## OpenWebUI Ollama Function

The `ollamafunction.py` provides AI-enhanced Splunk querying from the OpenWebUI chat interface:

1. **Install in OpenWebUI**: Settings → Admin Settings → Functions → Add Function
2. **Copy contents** of `ollamafunction.py` and save
3. **Example queries**:
   - "Find errors in llm index **with insights**"
   - "What indexes are available?"
   - "search index=mcp | head 10"

<img width="1600" height="900" alt="OpenWebUI chat using the SIEMulator Splunk Pipe to run search index=mcp against Splunk 10" src="docs/screenshots/openwebui-splunk-function.png" />

---

## Project Files

### Core Components
- `docker-compose.yml` - All service definitions
- `mcp-logger.js` - JSON-RPC logging proxy for MCP server
- `ollamafunction.py` - Splunk + AI integration function for OpenWebUI

### LLM Gateway Configs
- `bifrost/` - Bifrost config DB, `hec_shipper.py`, `keepalive.py`
- `litellm/config.yaml` - LiteLLM model and provider config
- `litellm/custom_callbacks.py` - Real-time HEC shipping callback

### Splunk Configurations
- `splunk-apps/siemulator_lab/` - Index definitions (llm, mcp, llmgateway, agent), macros and inputs
- `splunk-uf-configs/` - Universal Forwarder file monitor config
- `mcp-ta_014.tgz` - MCP Technology Add-on (v0.1.4)
- `TA-ollama-v0.1.6.tgz` - Ollama Technology Add-on (v0.1.6)
- `ta-llm-gateway_038.tgz` - LLM Gateway Technology Add-on (v0.3.8)

### Security Testing
- `llmgateway-test.yaml` - OWASP LLM Top 10 tests via gateway
- `owasp-mcp-test.yaml` - OWASP LLM Top 10 tests via MCP
- `owasp-gateway-test.yaml` - Extended gateway security tests
- `mcp-test.yaml` - Basic MCP functionality tests

`owasp-gateway-test.yaml`, `owasp-mcp-test.yaml` and `mcp-test.yaml` are graded by a local `qwen2.5:7b`. Pull it once: `docker exec security-range-ollama ollama pull qwen2.5:7b`. Run suites one at a time: they share one Ollama.
- `owasp-llm-test.yaml`, `owasp-simple-test.yaml` - Direct Ollama OWASP tests
- `agentic-2026-promptfoo.yaml`, `agentic-2026-replay-promptfoo.yaml` - OWASP Agentic 2026 evaluations (need the companion emulator)
- `agentic-2026-*.spl`, `threat-detection-searches.spl` - Detection searches

### Local Verification
- `create-isolated-lab.py` - Makes a separate lab with its own ports, credentials and volumes
- `tests/` - Unit tests for the Bifrost shipper and live checks for Splunk, TAs, gateways and OpenWebUI

### Log Directories
- `logs/mcp-jsonrpc.log` - MCP JSON-RPC captured traffic
- `logs/ollama.log` - Ollama server logs

---

## Verify Changes in an Isolated Lab

Needs Python 3 with PyYAML. Pass `--accept-splunk-terms` only if you accept the Splunk General Terms.

```bash
python3 create-isolated-lab.py --accept-splunk-terms
(cd live-lab && docker compose up -d && docker compose exec ollama ollama pull llama3.2:latest)
python3 seed_mcp.py live-lab
python3 -m unittest discover -s tests -v
python3 tests/live_splunk10.py live-lab
python3 tests/live_gateways.py live-lab
python3 tests/live_openwebui.py live-lab
```

---

## Troubleshooting

**1. No logs in Splunk indexes**
```bash
docker logs security-range-splunk-uf
ls -la logs/
docker exec security-range-splunk netstat -tlnp | grep 9997
```

**2. Gateway not logging to Splunk**
```bash
# Bifrost HEC shipper status
docker logs security-range-bifrost-shipper --tail 20

# LiteLLM logs
docker logs security-range-litellm --tail 20
```

**3. MCP Server not responding**
```bash
docker logs security-range-ollama-mcp
```

**4. Ollama model not found**
```bash
docker exec security-range-ollama ollama list
docker exec security-range-ollama ollama pull llama3.2
```

**Ollama requests time out while `ollama ps` shows `Stopping...`**: a request is still generating a very long answer. `./start-lab.sh` sets a 1024-token default limit on `llama3.2`; if you pulled the model yourself, rerun `./start-lab.sh` or `docker compose restart ollama`.

**5. Port conflicts**
```bash
sudo netstat -tulpn | grep -E "(8000|8088|11435|3456|8090|4001)"
sudo systemctl stop ollama  # if local Ollama is running
```

**6. Full restart**
```bash
docker compose restart        # keep volumes
docker compose down -v && docker compose up -d  # destroy data
```

---

## Important Notes

- **Ollama v0.40.24**: Upgraded from 0.3.12. Server log fields differ between versions; use `index=llmgateway` for prompt and response text
- **Ollama port**: Container maps to host port **11435** (not 11434, to avoid conflicts with a local Ollama install)
- **File monitoring**: Log files in `./logs/` are monitored exclusively by the Splunk UF — the Splunk indexer does not duplicate-monitor them
- **HEC token**: All components share `SPLUNK_HEC_TOKEN` from `.env`; index/sourcetype is set in each sender's payload
- **Resource requirements**: 16 GB+ RAM recommended

---

**Developed by**: Rod Soto  
**Companion project**: [agentic-llm-mcp-threat-emulator](https://github.com/rsfl/agentic-llm-mcp-threat-emulator)  
**Focus**: MITRE ATLAS AI/ML Threat Detection Lab
