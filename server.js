// server.js
import 'dotenv/config';
import express from "express";
import bodyParser from "body-parser";
import handler, { sendTestEmail } from "./api/generate.js";

const app = express();
app.use(bodyParser.json());

app.post("/api/generate", async (req, res) => {
  try {
    await handler(req, res);
  } catch (err) {
    console.error("Unhandled error in /generate:", err);
    res.status(500).json({ error: "Internal server error" });
  }
});

// Backwards-compatible alias (original endpoint)
app.post("/generate", async (req, res) => {
  try {
    await handler(req, res);
  } catch (err) {
    console.error("Unhandled error in /generate:", err);
    res.status(500).json({ error: "Internal server error" });
  }
});

// Debug endpoint to send a one-off test email and return the result
app.get('/debug/send-test-email', async (req, res) => {
  try {
    await sendTestEmail(req, res);
  } catch (err) {
    console.error('Unhandled error in /debug/send-test-email:', err);
    res.status(500).json({ error: 'Internal server error' });
  }
});

const port = process.env.PORT || 3000;
app.listen(port, () => {
  console.log(`Server running on http://localhost:${port}`);
});
