// api/generate.js
import fetch from 'node-fetch';
import nodemailer from 'nodemailer';
import fs from 'fs';
import path from 'path';

const {
  GOOGLE_GEMINI_API_KEYS,
  GEMINI_API_URL,
  GEMINI_PAYLOAD_TEMPLATE,
  GEMINI_PAYLOAD_MODE,
  GEMINI_MODEL,
  GEMINI_USE_QUERY_API_KEY,
  SMTP_HOST,
  SMTP_PORT,
  SMTP_SECURE,
  SMTP_USER,
  SMTP_PASS,
  ALERT_EMAIL_FROM,
  ALERT_EMAIL_TO,
  WARNED_KEYS_FILE
} = process.env;

if (!GOOGLE_GEMINI_API_KEYS) {
  console.warn('Warning: GOOGLE_GEMINI_API_KEYS not set in env');
}
const keys = (GOOGLE_GEMINI_API_KEYS || '').split(',').map(k => k.trim()).filter(Boolean);

function maskKey(k) {
  if (!k) return '<empty>';
  if (k.length <= 8) return k.replace(/./g, '*');
  return `${k.slice(0,4)}...${k.slice(-4)}`;
}
// persisted warned keys file (best-effort). If not provided, we keep it in-memory only.
const warnedFile = WARNED_KEYS_FILE || path.join(process.cwd(), '.warned_keys.json');
let warnedSet = new Set();
try {
  if (fs.existsSync(warnedFile)) {
    const raw = fs.readFileSync(warnedFile, 'utf8');
    const arr = JSON.parse(raw || '[]');
    if (Array.isArray(arr)) warnedSet = new Set(arr.map(Number));
  }
} catch (err) {
  console.warn('Could not load warned keys file:', err?.message || err);
}

function persistWarnedSetSync() {
  try {
    fs.writeFileSync(warnedFile, JSON.stringify([...warnedSet]), 'utf8');
  } catch (err) {
    console.warn('Could not persist warned keys to file:', err?.message || err);
  }
}

let transporter = null;
if (SMTP_HOST && SMTP_PORT && SMTP_USER && SMTP_PASS) {
  try {
    transporter = nodemailer.createTransport({
      host: SMTP_HOST,
      port: Number(SMTP_PORT),
      secure: SMTP_SECURE === 'true' || SMTP_SECURE === '1',
      auth: {
        user: SMTP_USER,
        pass: SMTP_PASS,
      },
    });
    // Verify transporter configuration (will attempt a connection handshake)
    transporter.verify().then(() => {
      console.log('SMTP transporter created and verified successfully');
    }).catch((err) => {
      console.warn('SMTP transporter created but verification failed:', err?.message || err);
    });
  } catch (err) {
    console.warn('Could not create SMTP transporter:', err?.message || err);
  }
} else {
  const missing = [];
  if (!SMTP_HOST) missing.push('SMTP_HOST');
  if (!SMTP_PORT) missing.push('SMTP_PORT');
  if (!SMTP_USER) missing.push('SMTP_USER');
  if (!SMTP_PASS) missing.push('SMTP_PASS');
  console.warn('SMTP not fully configured (missing):', missing.join(', ') || '(none)');
}

async function sendAlertEmail(keyIndex) {
  if (!transporter) {
    console.warn('No SMTP transporter configured; skipping alert email');
    return;
  }
  if (!ALERT_EMAIL_TO) {
    console.warn('ALERT_EMAIL_TO not set; skipping alert email');
    return;
  }

  const subject = `API Key #${keyIndex} has reached its limit`;
  const text = `API Key #${keyIndex} has reached its limit. Please prepare the next batch of 10 keys.`;
  const mailOptions = {
    from: ALERT_EMAIL_FROM || ALERT_EMAIL_TO,
    to: ALERT_EMAIL_TO,
    subject,
    text,
  };

  console.log(`Attempting to send alert email for key #${keyIndex} -> to=${ALERT_EMAIL_TO} from=${mailOptions.from} subject=${subject}`);
  try {
    const info = await transporter.sendMail(mailOptions);
    console.log(`Alert email sent for key #${keyIndex} to ${ALERT_EMAIL_TO}; messageId=${info.messageId || 'n/a'}`);
    if (info.response) console.log('SMTP response:', info.response);
  } catch (err) {
    // Nodemailer errors can include response and code
    console.error('Failed to send alert email:', err?.message || err);
    if (err.response) console.error('SMTP response:', err.response);
    if (err.code) console.error('SMTP error code:', err.code);
  }
}

// Expose a debug endpoint to send a one-off test email and return detailed result.
export async function sendTestEmail(req, res) {
  const target = ALERT_EMAIL_TO || process.env.USER_EMAIL;
  if (!transporter) {
    const msg = 'No SMTP transporter configured; cannot send test email';
    console.warn(msg);
    if (res) return res.status(500).json({ error: msg });
    throw new Error(msg);
  }
  if (!target) {
    const msg = 'No ALERT_EMAIL_TO or USER_EMAIL configured; cannot send test email';
    console.warn(msg);
    if (res) return res.status(500).json({ error: msg });
    throw new Error(msg);
  }

  const mailOptions = {
    from: ALERT_EMAIL_FROM || target,
    to: target,
    subject: 'Test email from Gemini-rotate server',
    text: `This is a test email from your Gemini key-rotation server. Time: ${new Date().toISOString()}`,
  };

  console.log('Debug: attempting test email ->', { to: target, from: mailOptions.from });
  try {
    const info = await transporter.sendMail(mailOptions);
    console.log('Debug: test email sent; info=', info);
    if (res) return res.status(200).json({ ok: true, info });
    return { ok: true, info };
  } catch (err) {
    console.error('Debug: failed to send test email:', err?.message || err);
    if (err.response) console.error('Debug: SMTP response:', err.response);
    if (err.code) console.error('Debug: SMTP error code:', err.code);
    if (res) return res.status(500).json({ ok: false, error: err?.message || String(err), response: err.response, code: err.code });
    throw err;
  }
}

function isRateLimitResponse(status, bodyText) {
  if (status === 429) return true;
  if (!bodyText) return false;
  const lower = (bodyText || '').toLowerCase();
  if (lower.includes('quota') || lower.includes('rate limit') || lower.includes('rate_limit') || lower.includes('exceeded') || lower.includes('1500')) return true;
  return false;
}

export default async function handler(req, res) {
  if (req.method !== 'POST') {
    res.setHeader('Allow', 'POST');
    return res.status(405).json({ error: 'Method not allowed. Use POST /generate' });
  }

  const body = req.body;
  if (!body || typeof body.prompt !== 'string') {
    return res.status(400).json({ error: 'Bad request. JSON body with `prompt` string required.' });
  }

  if (!GEMINI_API_URL) {
    return res.status(500).json({ error: 'Server misconfigured: GEMINI_API_URL not set' });
  }

  if (!keys || keys.length === 0) {
    return res.status(500).json({ error: 'Server misconfigured: no GOOGLE_GEMINI_API_KEYS provided' });
  }

  let lastError = null;

  for (let i = 0; i < keys.length; i++) {
    const key = keys[i];
    const keyIndex = i + 1;

    try {
      let url = GEMINI_API_URL;
      const headers = {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      };

      if (GEMINI_USE_QUERY_API_KEY === 'true' || GEMINI_USE_QUERY_API_KEY === '1') {
        const delim = url.includes('?') ? '&' : '?';
        url = `${url}${delim}key=${encodeURIComponent(key)}`;
      } else {
        headers['Authorization'] = `Bearer ${key}`;
      }

      // Log which key we're trying (mask full key)
      console.log(`Using API key #${keyIndex} ${maskKey(key)} to call ${GEMINI_API_URL}`);

      // Build request payload. By default we use { prompt: body.prompt }.
      // You can override using GEMINI_PAYLOAD_TEMPLATE which should be a JSON string
      // containing the token <<PROMPT>> where the prompt text should be inserted.
      // Example: '{"instances": [{"input": <<PROMPT>>}] }'
      // The placeholder will be replaced with a JSON string of the prompt.
      let payload = null;
      if (GEMINI_PAYLOAD_TEMPLATE) {
        try {
          const replaced = GEMINI_PAYLOAD_TEMPLATE.split('<<PROMPT>>').join(JSON.stringify(body.prompt));
          payload = JSON.parse(replaced);
        } catch (err) {
          console.warn('Invalid GEMINI_PAYLOAD_TEMPLATE or replacement failed, falling back to default payload:', err?.message || err);
          payload = { prompt: body.prompt };
        }
      } else if (GEMINI_PAYLOAD_MODE === 'ggl_generate_text') {
        // Google Generative Language style: { model: 'models/text-bison-001', prompt: { text: '...' } }
        payload = { model: GEMINI_MODEL || 'models/text-bison-001', prompt: { text: body.prompt } };
      } else if (GEMINI_PAYLOAD_MODE === 'instances') {
        // Generic instances array: { instances: [{ input: '...' }] }
        payload = { instances: [{ input: body.prompt }] };
      } else {
        payload = { prompt: body.prompt };
      }

      const resp = await fetch(url, {
        method: 'POST',
        headers,
        body: JSON.stringify(payload),
      });

      const text = await resp.text().catch(() => null);
      let json = null;
      try { json = text ? JSON.parse(text) : null; } catch (e) { /* not json */ }

      if (resp.ok) {
        const responsePayload = json ?? { raw: text ?? '' };
        return res.status(200).json({ keyIndex, keyUsed: keyIndex, geminiResponse: responsePayload });
      }

      if (isRateLimitResponse(resp.status, text)) {
        lastError = { code: resp.status, message: text || 'rate limit / quota' };
        console.warn(`Key #${keyIndex} rate limited. Rotating to next key. Response:`, text);

        // log RetryInfo if available
        try {
          const parsed = json || (text ? JSON.parse(text) : null);
          if (parsed && parsed.error && parsed.error.details) {
            const retry = parsed.error.details.find(d => d['@type'] && d['@type'].includes('RetryInfo'));
            if (retry && retry.retryDelay) {
              console.log(`Detected RetryInfo.retryDelay=${retry.retryDelay} for key #${keyIndex}`);
            }
          }
        } catch (err) {
          // ignore parse errors
        }

        if ([5, 8, 10].includes(keyIndex) && !warnedSet.has(keyIndex)) {
          console.log(`Preparing to send warning email for key #${keyIndex}`);
          warnedSet.add(keyIndex);
          try {
            persistWarnedSetSync();
            console.log('Persisted warned keys:', [...warnedSet]);
          } catch (err) {
            console.warn('Failed to persist warned keys:', err?.message || err);
          }
          try {
            await sendAlertEmail(keyIndex);
            console.log(`sendAlertEmail completed for key #${keyIndex}`);
          } catch (err) {
            console.error('Error sending alert email:', err?.message || err);
          }
        } else {
          if ([5,8,10].includes(keyIndex)) console.log(`Warning email already sent earlier for key #${keyIndex}; skipping email.`);
        }

        continue; // try next key
      } else {
        lastError = { code: resp.status, message: text || JSON.stringify(json) };
        console.warn(`Key #${keyIndex} failed with status ${resp.status}: ${text}`);
        continue;
      }
    } catch (err) {
      lastError = { message: err?.message || String(err) };
      console.error(`Error using key #${keyIndex}:`, err);
      continue;
    }
  }

  return res.status(502).json({ error: 'All API keys exhausted or failed', lastError });
}
