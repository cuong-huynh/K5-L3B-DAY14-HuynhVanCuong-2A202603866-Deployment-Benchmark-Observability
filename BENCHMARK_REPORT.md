# Benchmark & Observability Report — Day 14

**Họ tên:** Huỳnh Văn Cường  
**MSSV:** 2A202603866  
**Ngày chạy:** 26/11/2026  
**Môi trường:** Windows 10 · Python 3.12 · Docker Desktop 29.9.3

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | < 500 ms | Khớp mặc định `load_test.py`; đủ cho UX chat, vẫn dung nạp jitter mock |
| Error rate `/ask` | < 2 % | Khớp error budget lab; mock LLM cố ý ~1% lỗi upstream |
| Accuracy trên golden dataset | ≥ 80 % | Quality gate mặc định; chặn regression trước deploy |

---

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 4.14 | 202.1 | 242.8 | 1701.1 | 1.00% | PASS |
| 10 | 41.12 | 198.1 | 461.7 | 1695.4 | 0.67% | PASS |
| 50 | 66.77 | 430.0 | 1653.7 | 2282.8 | 1.00% | FAIL (p95) |
| 100 | 37.95 | 1290.5 | 5175.0 | 5815.8 | 0.33% | FAIL (p95) |

**Nhận xét:** RPS tăng gần tuyến tính từ c=1→10→50 (4→41→67) rồi **giảm** ở c=100 vì queueing: mỗi request giữ event loop ~200ms+, quá nhiều concurrent làm latency nổ và throughput bão hòa. Nút thắt là latency LLM mock + single-process asyncio, không phải mạng.

### 2.2 Tail latency

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| 0 | 221.6 | 452.9 | 517.4 |
| 0.03 (mặc định) | 248.7 | 526.6 | 1660.8 |
| 0.1 | 389.0 | 1703.0 | 1990.3 |

**Nhận xét:** **p99** (và p95 khi slow rate cao) nhạy nhất với request chậm; avg chỉ tăng nhẹ. SLO không nên đặt theo average vì average che tail latency — vài request 1.5s vẫn làm p99 xấu trong khi avg trông “ổn”.

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---|---|---|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | 100% (23/23) |
| Avg tokens / câu | 57.9 | 108.8 | 113.1 |
| Tổng cost (USD) | 0.000415 | 0.000758 | 0.000786 |
| Cost / câu đúng (USD) | 0.000415 | 0.000036 | 0.000034 |
| Quality gate | FAIL | PASS | PASS (min 100%) |

**Những câu v2 trả lời sai ban đầu và cách bạn sửa:**

| ID | Keyword bị thiếu | Bạn đã sửa gì |
|---|---|---|
| security-02 | token, hết hạn, chữ ký | Thêm entry KB về JWT vs API key (token có chữ ký + hết hạn) |
| scaling-03 | cpu, memory, custom metrics | Thêm entry KB về Kubernetes HPA |

**Nhận xét về trade-off chất lượng / chi phí / latency giữa v1 và v2:**  
v2 tốn ~2× token/câu nhưng **cost/câu đúng** rẻ hơn ~10× vì accuracy cao. Latency hơi cao hơn do bước retrieval — đổi chất lượng lấy chút chi phí/latency là đáng.

### Quality gate trong CI (Exercise 7.3)

`run_eval.py` exit code ≠ 0 khi quality gate FAIL → dùng để chặn merge:

```yaml
# .github/workflows/eval-gate.yml
name: Eval quality gate
on: [pull_request]
jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.11" }
      - run: pip install -r 06-lab-complete/benchmark-observability/develop/requirements.txt
      - name: Start agent v2
        run: |
          cd 06-lab-complete/benchmark-observability/develop
          AGENT_VERSION=v2 PORT=8002 python app.py &
          sleep 3
      - name: Eval vs baseline (fail blocks merge)
        run: |
          cd 06-lab-complete/benchmark-observability/develop
          python eval/run_eval.py --url http://localhost:8002 \
            --baseline reports/eval_v2_fixed.json --min-accuracy 1.0
```

---

## 4. Observability stack (production)

### 4.1 Screenshot

- [x] Dashboard Grafana khi đang có tải — `screenshots/grafana-dashboard.png`
- [x] Một trace chậm trong Jaeger — `screenshots/jaeger-slow-trace.png`
- [x] Một trace lỗi trong Jaeger — `screenshots/jaeger-error-trace.png`
- [x] Trang Alerts Prometheus ≥ 2 alert firing — `screenshots/prometheus-alert-firing.png`  
  (đã quan sát `AgentHighErrorRate` + `AgentHighLatencyP95` firing cùng lúc khi inject fault)

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.25` | `AgentHighErrorRate` | ~1 phút (`for: 1m`) | Error rate / LLM calls ok-error |
| B | `MOCK_SLOW_RATE=0.35` | `AgentHighLatencyP95` | ~2 phút (`for: 2m`, pending rồi firing) | Latency p95 / LLM latency |
| C | (không chạy riêng) | `LLMCostBurnRateHigh` từng firing khi tải cao | ~vài phút | Cost burn rate USD/giờ |
| D | (không pause trong lần nộp) | `AgentInstanceDown` | — | Instances up |
| E | `AGENT_VERSION=v1` | không alert hạ tầng | — | Bảng version / retrieval hit |

**Thí nghiệm E:** Lỗi chất lượng không làm metric hạ tầng đỏ. Phát hiện bằng **eval/golden dataset trong CI**, feedback user, hoặc metric riêng (ví dụ thumbs-down rate).

### 4.3 Debug bằng trace

- `trace_id`: `db7fa7448a4262ccdda58f4c81588a31`
- Tổng thời gian: **1716.8 ms** (HTTP) / LLM **1695.8 ms**
- Span chiếm nhiều thời gian nhất: `chat mock-llm-small` (~1.7s, ~99% thời gian) — retrieval chỉ ~19 ms
- Dòng log tương ứng:

```json
{"ts":"2026-11-26T15:21:47.577682+00:00","level":"INFO","service":"observable-agent","event":"llm_call","trace_id":"db7fa7448a4262ccdda58f4c81588a31","model":"mock-llm-small","agent_version":"v2","llm_ms":1695.8,"status_followup":200}
```

Trace lỗi (503): `3b90ca19699d3ade5f4219bd8cf77321` — span `chat ...` raise upstream 503 mock; log `event=llm_error` cùng `trace_id`.

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

| Số instance | RPS (Aggregated) | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | 64.47 | 200 | 490 | 1700 | 76 / 7618 |
| 3 | 64.07 | 200 | 700 | 1700 | 85 / 7596 |

**Giải thích kết quả:** Scale 1→3 **không cải thiện** RPS/p95 (thậm chí p95 hơi xấu hơn). Nút thắt là **latency LLM mock (~200ms +, có slow tail 1.5s)**, không phải CPU của FastAPI. Thêm instance chỉ chia request nhưng mỗi request vẫn chờ LLM → p95 vẫn bị tail latency chi phối. Muốn nhanh hơn phải giảm `MOCK_SLOW_RATE` / latency model, cache, hoặc async batch — không chỉ scale ngang.

---

## 6. Kết luận

- 3 điều học được:
  1. p95/p99 phản ánh trải nghiệm người dùng thật hơn average.
  2. Cost/câu đúng tốt hơn cost/câu khi so RAG vs non-RAG.
  3. Observability hạ tầng không bắt được regression chất lượng — cần eval gate; scale ngang không giúp nếu nút thắt là LLM.
- Production thật sẽ thêm: synthetic probe từ ngoài LB, budget alert theo tenant, sampling trace khi traffic cao.
