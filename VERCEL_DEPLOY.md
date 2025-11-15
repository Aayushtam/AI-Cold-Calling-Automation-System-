# Deploy to Vercel

## Quick Steps

### 1. Initialize Git (if not already done)
```powershell
cd C:\Users\arjun\Desktop\sendora_assignment
git init
git add .
git commit -m "Initial commit: Gemini key-rotation server"
```

### 2. Create a GitHub Repository
- Go to https://github.com/new
- Create a new repository (e.g., `gemini-rotate-server`)
- Push your code:
```powershell
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
git branch -M main
git push -u origin main
```

### 3. Deploy on Vercel
- Go to https://vercel.com/import
- Select **Import Project**
- Choose **From Git Repository** and paste your GitHub repo URL
- Vercel will auto-detect the `vercel.json` config
- Click **Deploy**

### 4. Set Environment Variables in Vercel
After deployment starts, go to **Project Settings → Environment Variables** and add:

```
GOOGLE_GEMINI_API_KEYS=key1,key2,key3,...,key10
GEMINI_API_URL=https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent
GEMINI_USE_QUERY_API_KEY=true
GEMINI_PAYLOAD_TEMPLATE={"model":"models/gemini-2.5-flash","contents":[{"parts":[{"text":<<PROMPT>>}]}]}

SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_SECURE=false
SMTP_USER=your-email@gmail.com
SMTP_PASS=your-app-password
ALERT_EMAIL_FROM=your-email@gmail.com
ALERT_EMAIL_TO=recipient@example.com

WARNED_KEYS_FILE=/tmp/.warned_keys.json
```

**Note on WARNED_KEYS_FILE:** Vercel serverless functions have ephemeral storage. Each function invocation gets a fresh `/tmp` directory. The `.warned_keys.json` file will not persist across invocations. This means:
- Alert emails **will still be sent once per deployment** (during function execution).
- After the function restarts (new deployment or timeout), the file resets and alerts may re-send if the same key hits rate-limit again.

For **persistent warned-keys tracking across invocations**, upgrade to a persistent solution:
- Use Vercel PostgreSQL / KV Store, or
- Use Redis / external database.

### 5. Test the Deployment
Once deployed, Vercel will give you a URL like `https://your-project.vercel.app`.

Test the endpoint:
```powershell
Invoke-RestMethod -Method Post -Uri "https://your-project.vercel.app/generate" -ContentType 'application/json' -Body '{"prompt":"Write me a 4-step LinkedIn cold outreach for a SaaS founder."}'
```

Test email alerts:
```powershell
Invoke-RestMethod -Method Get -Uri "https://your-project.vercel.app/debug/send-test-email"
```

### 6. Integrate with n8n
In n8n, create an HTTP Request node:
- **Method:** POST
- **URL:** `https://your-project.vercel.app/generate`
- **Body (JSON):**
```json
{
  "prompt": "{{ $json.your_prompt_field }}"
}
```

## Troubleshooting

### "Build failed" error
- Check `vercel.json` syntax
- Ensure all dependencies in `package.json` are listed
- Run `npm install` locally first and verify it works

### Email alerts not working on Vercel
- SMTP is working (the test endpoint confirms it)
- The issue is `.warned_keys.json` doesn't persist across function invocations on serverless
- Either: (a) expect emails to re-send on each deployment, or (b) upgrade to persistent storage

### 502 / 503 errors
- Check logs in Vercel dashboard: **Deployments → [your deployment] → Logs**
- Ensure env vars are set correctly
- Test `/debug/send-test-email` endpoint to confirm SMTP works

## File Structure
```
sendora_assignment/
├── server.js                 # Main Express server
├── api/
│   └── generate.js          # Handler logic + sendTestEmail export
├── package.json             # Node dependencies
├── vercel.json              # Vercel build config
├── .env.example             # Template for env vars
├── .gitignore               # Git ignore rules
└── README.md                # This file
```

## Next Steps
- Monitor function logs in Vercel dashboard
- Set up error alerts (Sentry, DataDog, etc.)
- Consider upgrading to persistent storage for production reliability
