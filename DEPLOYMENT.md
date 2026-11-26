# Deployment Information

## Public URL

*(điền sau khi deploy)*  
`https://________________.up.railway.app`

## Platform

Railway (ưu tiên) — config: `06-lab-complete/railway.toml`  
Backup: Render Blueprint — `06-lab-complete/render.yaml`

## Cách deploy (Railway)

```bash
cd 06-lab-complete
railway login
railway init
railway add --database redis   # hoặc tạo Redis trên dashboard
railway variables set AGENT_API_KEY=your-secret-key ENVIRONMENT=production
# gắn REDIS_URL của Redis service vào service agent
railway up
railway domain
```

## Test Commands (CP6)

```bash
export BASE="https://YOUR-APP.up.railway.app"
export AGENT_API_KEY="your-secret-key"

curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/health"     # 200
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ready"      # 200
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" \
  -H 'Content-Type: application/json' -d '{"question":"Hello"}'   # 401
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" \
  -H 'Content-Type: application/json' -H "X-API-Key: $AGENT_API_KEY" \
  -d '{"question":"Hello"}'   # 200
```

## Environment Variables Set

- `PORT` (platform inject)
- `REDIS_URL`
- `AGENT_API_KEY`
- `ENVIRONMENT=production`
- `RATE_LIMIT_PER_MINUTE`
- `DAILY_BUDGET_USD`
- `LOG_LEVEL` (nếu dùng)

## Screenshots

- `screenshots/dashboard.png` — *(sau deploy)*
- `screenshots/running.png` — *(sau deploy)*
- `screenshots/test.png` — *(sau deploy)*

## Trạng thái hiện tại

- Code Part 6 sẵn sàng deploy (`railway.toml` / `render.yaml` đạt static check).
- CLI Railway đã cài (`railway 5.75.0`) nhưng **chưa login** trên máy này → chưa có public URL.
- Sau khi bạn chạy `railway login` + `railway up`, cập nhật URL và 3 ảnh deploy ở trên.
