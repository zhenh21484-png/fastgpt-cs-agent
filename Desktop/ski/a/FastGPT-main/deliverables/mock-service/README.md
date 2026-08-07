# FastGPT CS Ticket — Mock Order & Ticket Service

## Local Run

```bash
pip install -r requirements.txt
python app.py
# → http://localhost:5000
```

## Deploy to Render (Free Tier)

1. Push this folder to a GitHub repo (or use Render's "Public Git repository").
2. In Render dashboard, click **New → Web Service**.
3. Connect the repo. Configure:
   - **Name:** fastgpt-cs-mock
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT`
   - **Free Instance Type:** Yes
4. Click **Deploy**. After ~2 min you'll get a URL like `https://fastgpt-cs-mock.onrender.com`.
5. Verify: `curl https://fastgpt-cs-mock.onrender.com/order?orderId=10001`

> Note: Free Render instances spin down after 15 min of inactivity. First request after idle takes ~30s. Use a cron-job pinger (e.g. uptimerobot.com) to keep it warm if desired.
