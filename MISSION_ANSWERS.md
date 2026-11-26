# Day 14 Lab - Mission Answers

**Họ tên:** Huỳnh Văn Cường  
**MSSV:** 2A202603866  
**Lớp:** L3B  
**Repo:** https://github.com/cuong-huynh/K5-L3B-DAY14-HuynhVanCuong-2A202603866-Deployment-Benchmark-Observability

---

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found

Trong `01-localhost-vs-production/develop/app.py` mình tìm được các anti-pattern sau:

1. **Hardcode secret** — `OPENAI_API_KEY = "sk-hardcoded-fake-key-never-do-this"` và `DATABASE_URL` có password trong code (dòng 17–18). Push GitHub là lộ key.
2. **Config cứng trong code** — `DEBUG = True`, `MAX_TOKENS = 500` không đọc từ env; không đổi được theo môi trường.
3. **Print thay vì logging** — `print(f"[DEBUG] Using key: {OPENAI_API_KEY}")` vừa thiếu structured log vừa **in secret ra stdout**.
4. **Không có health / readiness** — không có `/health` hay `/ready`; platform cloud không biết khi nào restart hay ngắt traffic.
5. **Bind localhost + port cứng + reload** — `host="localhost"`, `port=8000`, `reload=True`: trong container/cloud không nhận traffic từ ngoài, PORT platform inject cũng bị bỏ qua, reload không hợp production.
6. **Không graceful shutdown** — không bắt SIGTERM / lifespan cleanup; request đang chạy dễ bị cắt khi scale/deploy.

Một khác biệt rõ với `production/app.py`: develop hardcode key (dòng 17), production đọc `OPENAI_API_KEY` / `AGENT_API_KEY` qua `config.settings` từ env và không log secret.

### Exercise 1.2: Chạy bản develop

```text
curl -X POST "http://localhost:8000/ask?question=Hello"
→ {"answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic."}
```

Gửi JSON body bị **422** vì endpoint nhận `question` qua **query** (đúng lưu ý README K5 #3):

```text
HTTP 422 — Field required: query.question
```

Nó chạy được trên laptop, nhưng chưa production-ready vì các anti-pattern ở 1.1.

### Exercise 1.3: Comparison table

| Feature | Develop | Production | Why Important? |
|---------|---------|------------|----------------|
| Config | Hardcode key/port/DEBUG trong code | Env vars qua `config.Settings` | Đổi secret/config theo môi trường, không sửa code, không lộ key trên Git |
| Health check | Không có | `/health` (liveness) + `/ready` (readiness) | Platform biết process còn sống và khi nào nhận traffic |
| Logging | `print()` kèm secret | JSON structured log, không log key | Dễ scrape vào Loki/Datadog; tránh lộ credential |
| Shutdown | Tắt đột ngột | Lifespan + SIGTERM handler | Hoàn thành request đang bay trước khi tắt (rolling deploy) |
| Bind / Port | `localhost:8000` cứng | `0.0.0.0` + `PORT` từ env | Chạy được trong container/cloud; khớp PORT Railway/Render inject |
| CORS / API surface | Chỉ `/` và `/ask` | CORS theo config + `/metrics` | Kiểm soát origin; metrics cho monitor |

Kết quả gọi bản production (JSON body):

```text
POST /ask → {"question":"Hello","answer":"...(mock)...","model":"gpt-4o-mini"}
GET /health → {"status":"ok","uptime_seconds":...,"version":"1.0.0",...}
GET /ready → {"ready":true}
```

---

## Part 2: Docker

### Exercise 2.1: Dockerfile questions

1. **Base image:** `python:3.11` (full distro, ~1 GB) trong `02-docker/develop/Dockerfile`.
2. **Working directory:** `/app` (`WORKDIR /app`).
3. **Vì sao COPY `requirements.txt` trước?** Để Docker cache layer `pip install`: đổi code app không làm cài lại deps nếu requirements không đổi.
4. **CMD vs ENTRYPOINT:** `CMD` là lệnh mặc định, dễ bị `docker run ... lệnh-khác` ghi đè; `ENTRYPOINT` cố định entrypoint, tham số `docker run` thường gắn thêm vào. Dockerfile develop dùng `CMD ["python", "app.py"]`.

### Exercise 2.2: Chạy container develop

```text
docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .
docker run -p 8000:8000 my-agent:develop
POST /ask?question=What%20is%20Docker%3F
→ {"answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"}
```

### Exercise 2.3: Image size comparison

Đo bằng `docker images my-agent`:

| Tag | Size |
|-----|------|
| develop (`python:3.11` single-stage) | **1670 MB** (1.67 GB) |
| advanced (`python:3.11-slim` multi-stage) | **240 MB** |

- Difference: develop lớn hơn advanced khoảng **1430 MB** ≈ **(1430/1670) × 100% ≈ 85.6%** nhỏ hơn khi dùng multi-stage.
- Stage 1 (builder): cài gcc/libpq + pip `--user`. Stage 2 (runtime): chỉ copy site-packages + code, user non-root, không mang build tools → image gọn.

### Exercise 2.4: Compose stack

```
Client → nginx:80 → agent:8000
              ↑
     redis:6379 · qdrant:6333  (mạng internal)
```

Services: **agent**, **redis**, **qdrant**, **nginx**. Test qua Nginx:

```text
GET  http://localhost/health → {"status":"ok",...}
POST http://localhost/ask    → mock answer 200
```

Chạy với `docker compose -p k5-day14-docker up -d --build` (có `.env.local` trống).

---

## Part 3: Cloud Deployment

Deploy agent Part 6 (`06-lab-complete/`), không deploy mẫu `03-cloud-deployment/`.

### Railway vs Render (so sánh config)

| | `railway.toml` | `render.yaml` |
|---|---|---|
| Kiểu | TOML ngắn | Blueprint YAML (nhiều service) |
| Build | `builder = "DOCKERFILE"` | `runtime: docker` + `dockerfilePath` |
| Health | `healthcheckPath = "/health"` | `healthCheckPath: /health` |
| Secret | set trên dashboard / CLI | `generateValue: true` / `sync: false` (không hardcode) |
| Redis | tạo service Redis riêng, gắn `REDIS_URL` | khai báo `type: redis` + `fromService` |

### Exercise 3.3 — Cloud Run pipeline (đọc, không deploy)

`cloudbuild.yaml` + `service.yaml`: Cloud Build build image → push Artifact Registry → deploy Cloud Run service với env/secrets; health check `/health`; scale theo request.

### Public URL

`https://agent-production-3e512c49.up.railway.app`  
Chi tiết + lệnh smoke test: `DEPLOYMENT.md`. Deploy Railway project `K5-L3B-DAY14-agent` (service `agent` + Redis).

---

## Part 4: API Security

### Exercise 4.1: API Key (develop)

- Key được check trong dependency `verify_api_key` (header `X-API-Key`).
- Thiếu key → **401**; sai key → **403**.
- Rotate: đổi `AGENT_API_KEY` trên env / platform, không sửa code.

```text
# Không key
HTTP/1.1 401 Unauthorized
{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}

# Có key (AGENT_API_KEY=secret-key-123)
HTTP/1.1 200 OK
{"question":"Hello","answer":"...(mock)..."}
```

### Exercise 4.2: JWT (production)

Lấy token: `POST /auth/token` với `student` / `demo123` (không phải admin/secret như CODE_LAB).

```text
POST /auth/token → access_token (Bearer), expires_in_minutes=60
# Token đã che: eyJhbGciOiJIUzI1NiIs...***
```

### Exercise 4.3: Rate limiting

- Algorithm: **Sliding Window Counter** (`rate_limiter.py` — deque timestamps trong 60s).
- User `student`: **10 req/phút**; admin: 100 req/phút (bypass bằng role riêng).
- Vòng lặp 20 lần với Bearer token:

```text
req1–10 → 200
req11–20 → 429 Too Many Requests
SUMMARY: 200×10, 429×10
```

### Exercise 4.4: Cost guard

`CostGuard` trong `cost_guard.py` (in-memory demo; production dùng Redis):

1. Trước khi gọi LLM: `check_budget(user_id)` — nếu cost user ≥ `$1/ngày` → **402**; global ≥ `$10/ngày` → **503**.
2. Sau response: `record_usage(user_id, input_tokens, output_tokens)` cộng chi phí theo giá token.
3. Cảnh báo khi dùng ≥ 80% budget ngày.
4. Reset theo ngày (record.day / global day).

Rate limit bảo vệ **tốc độ / abuse**; cost guard bảo vệ **tiền LLM** — cần cả hai.

---

## Part 5: Scaling & Reliability

### Exercise 5.1–5.2: Health + graceful shutdown

- `/health` = **liveness** (process còn sống → platform restart nếu fail).
- `/ready` = **readiness** (đã load xong / Redis OK → LB mới route traffic; shutdown đặt ready=False).
- Graceful shutdown: bắt SIGTERM → ngừng nhận request mới → chờ in-flight → đóng connection.

### Exercise 5.3–5.5: Stateless + scale 3

State conversation nằm **Redis**, không RAM → nhiều instance vẫn giữ history.

```text
docker compose -p k5-day14-scaling up -d --build --scale agent=3
python test_stateless.py   # qua nginx :8080, POST /chat
```

Kết quả:

```text
Session ID: 9a1ae623-3f4d-4c9c-8537-57f18f9daecf
Request 1–5 served_by: instance-d2beb7, instance-3a307c, instance-df659a (3 instance)
✅ All requests served despite different instances!
History: 10 messages (5 user + 5 assistant) còn đủ qua Redis
```

Giải thích: Nginx round-robin sang 3 agent; session_id chung; history đọc/ghi Redis nên instance khác nhau vẫn thấy cùng hội thoại. RAM-only sẽ mất history khi request nhảy instance.

---

## Part 6: Final Project — check_production_ready.py

Đã hoàn thiện toàn bộ TODO trong `06-lab-complete/` (config, auth, Redis rate limit + cost guard, /health+/ready, JSON log, SIGTERM, multi-stage Dockerfile, compose, railway.toml/render.yaml).

Chạy trên Windows host (Docker Desktop bật):

```text
📋 Checklist Deliverable
     ✅ Dockerfile (multi-stage, < 500 MB)          — image 297 MB; docker stop exit 0, 1.1s
     ✅ docker-compose.yml (agent + redis)
     ✅ .dockerignore
     ✅ Health check endpoint (GET /health)
     ✅ Readiness endpoint (GET /ready)             — Redis down → /ready 503
     ✅ API Key authentication
     ✅ Rate limiting                               — 429 sau 5 req; restart vẫn 429 (Redis)
     ✅ Cost guard                                  — 402 khi budget ≈ 0
     ✅ Config từ environment variables
     ✅ Structured logging                          — 7 dòng JSON
     ⚠️  Graceful shutdown                          — Docker stop ✅; runtime SIGTERM ⚠️ trên Windows (os.name=nt)
     ✅ Public URL ready (Railway / Render config)
Result: 11/12 · 42/42 checks passed (không có ❌)
```

Ghi chú K5 README #2: để tiêu chí 11 runtime SIGTERM thành ✅ (PASS **12/12** chính thức) cần chạy `python check_production_ready.py` trong **WSL2/Linux** (`python -c "import os; print(os.name)"` → `posix`). Phần Docker graceful đã đạt.

---

## AI log

| Công cụ | Dùng để làm gì | Tự kiểm tra thế nào |
|---------|----------------|---------------------|
| Cursor Agent | CP1–CP8: Part 6 agent, load/eval, observability, Railway deploy | `check_production_ready` 11/12; public URL live; JSON/CSV khớp `BENCHMARK_REPORT`; Grafana/Jaeger/Prometheus screenshots |
