# Deployment Information

## Public URL

`https://agent-production-3e512c49.up.railway.app`

## Platform

Railway — project `K5-L3B-DAY14-agent`  
Config: `06-lab-complete/railway.toml`  
Backup Blueprint: `06-lab-complete/render.yaml`

Dashboard: https://railway.com/project/9007b2c2-5070-480f-8617-2cec5f1442eb

## Cách deploy (đã chạy)

```bash
cd 06-lab-complete
railway login
railway init --name K5-L3B-DAY14-agent
railway add --database redis
railway add --service agent
railway service link agent
railway variable set AGENT_API_KEY=lab-day14-secret-key ENVIRONMENT=production \
  RATE_LIMIT_PER_MINUTE=60 DAILY_BUDGET_USD=10
railway variable set 'REDIS_URL=${{Redis.REDIS_URL}}'
railway up --service agent
railway domain --service agent
```

## Test Commands (CP6) — đã verify

```bash
export BASE="https://agent-production-3e512c49.up.railway.app"
export AGENT_API_KEY="lab-day14-secret-key"

curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/health"     # 200
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ready"      # 200
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" \
  -H 'Content-Type: application/json' -d '{"question":"Hello"}'   # 401
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" \
  -H 'Content-Type: application/json' -H "X-API-Key: $AGENT_API_KEY" \
  -d '{"question":"Hello"}'   # 200
```

Kết quả thực tế: health 200 · ready 200 · ask không key 401 · ask có key 200.

## Environment Variables Set

- `PORT` (platform inject)
- `REDIS_URL` (reference `${{Redis.REDIS_URL}}`)
- `AGENT_API_KEY=lab-day14-secret-key`
- `ENVIRONMENT=production`
- `RATE_LIMIT_PER_MINUTE=60`
- `DAILY_BUDGET_USD=10`

## Screenshots

- `screenshots/dashboard.png` — Railway project dashboard
- `screenshots/running.png` — agent service SUCCESS / live
- `screenshots/test.png` — CP6 curl/API smoke test

## Trạng thái hiện tại

- Deploy SUCCESS trên Railway (service `agent` + Redis).
- Public URL live và 4 smoke test CP6 đều đúng.
