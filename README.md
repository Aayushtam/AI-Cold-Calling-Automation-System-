# 🚀 AI Cold Calling Automation System

Retell AI + Gemini Key Rotation Server + n8n Workflows + Supabase Logging

This repository contains a fully automated B2B outbound calling system built using:

Retell AI → For voice calls + real-time LLM agent

Custom Gemini Key Rotation Server (Vercel) → 10-key fallback, auto-switching, rate-limit recovery

n8n Workflows → For call triggering & call analysis

Supabase → For persistent logging, analytics & insights

The system automatically:

✔ Sends cold calls
✔ Analyzes every call
✔ Detects human vs voicemail
✔ Sends follow-up emails
✔ Logs everything in Supabase
✔ Automatically rotates Gemini keys
✔ Alerts when keys expire
✔ Ensures no prospect is called more than twice

# System Architecture

[Client] → [n8n Workflow 1: Send Call] → [Retell AI Call]
                                              ↓
                                   [n8n Workflow 2: Call Analysis]
                                              ↓
                                   [Gemini Key Rotation Server]
                                              ↓
                                       [Supabase Logging]
                                              ↓
                                       [Email Automations]


# Part 1 — Gemini Key Rotation Server

10 Gemini API Keys with Automatic Fallback

Keys stored in an ordered array.

Requests start at key 1 → if rate-limited → next key.

If key 5, 8, or 10 fails or expires, an alert email is automatically sent to you.

Server remembers the last used key index so load is distributed.

## Rate-Limiting Fallback Logic

Make request with current key

If Gemini returns: 429 — Rate Limit  
403 — Key Invalid  
500 — Internal Error
→ Automatically retry with next key

If all 10 keys fail → return fallback response + alert email

## Why This System Works

Ensures zero downtime

Prevents Retell call agent from crashing

Protects n8n workflow from long waits

Ensures consistent response even under high load

Part 2 — n8n Workflow 1 (Send Call)

This workflow:

✔ Cleans Input Data

Fixes URLs

Normalizes phone numbers

Extracts LinkedIn & website metadata

Generates dynamic Retell prompt (personalized)

✔ Scrapes Website + LinkedIn

Calls your Python scrapers

Extracts:

Industries

Services

Contact info

Company summary

✔ Generates Dynamic Retell Prompt

Sent to your Vercel Gemini server.

✔ Stores Metadata in Supabase

Prompt

Response

Company details

Phone number

Logs all Gemini API usage

✔ Triggers Retell AI Web Call

Sends dynamic prompt

Starts outbound call

🔎 Part 3 — n8n Workflow 2 (Call Analysis)

Triggered when Retell sends:

event: "call_analyzed"

🔍 Step 1 — Extract Call Data

Includes:

Transcript

Sentiment

Appointment booked

Whether call was voicemail

Full dynamic variables

Step 2 — Human vs Voicemail Branching
Case	Action
Human	→ Analyze intention
Voicemail	→ Send reconnect email (NO 2nd call)


Step 3 — User Intention Detection (JS Logic)

Your detection logic:

✔ INTERESTED

sentiment ≠ negative

NO appointment booked

transcript contains “interested”, “send me”, “more info”, etc.

✔ BOOKED_APPOINTMENT

appointment_booked = true

✔ REJECTED_OFFER

sentiment = negative OR

transcript contains “no”, “stop”, “don’t call”

✔ UNKNOWN

fallback

Step 4 — Email Automations
Intent	Email Sent	Description
Interested	“Warm follow-up with more info”	Uses Gemini
Booked Appointment	“Appointment Confirmation Email”	Uses Gemini
Rejected	Only log call	No email
Voicemail	“Reconnect Email”	Uses Gemini


## Supabase — Atomic & Accurate Writes
✔ Each call = 1 row in call_logs

Includes:

transcript

summary

sentiment

appointment_booked

voicemail flag

company

first_name

recording_url

created_at

## ✔ Accuracy Ensured by:
1. Single-point write

All writes happen in one node, preventing partial saves.

2. Row-level transactions

n8n sends full data → Supabase stores atomically.

3. No overwriting

Each call creates a new entry (immutable logs).

4. Consistent schemas

Field IDs mapped 1:1 to JSON keys.

⚠️ Error Handling

### ⭐ In Gemini Server

Try/catch around API call

If error → fallback to next key

After 3 failures → alert email

If 10 keys exhausted → return safe fallback message

⭐ In n8n Workflows

All HTTP nodes have retry enabled

Validation before using variables

Default values for missing fields

IF nodes prevent unintended branches

Supabase logging always happens, even on errors

⭐ In Retell → n8n Integration

If Retell sends a malformed payload → workflow stops safely at Filter node


## Failure Points & Mitigations

Potential Issue	Risk	Mitigation
Gemini API rate limits	LLM crashes	10-key fallback rotation
Scraper servers down	Missing insights	Default text inserted
Retell missing transcript	Breaks intention logic	Unknown status fallback
Email provider fail	Messages not delivered	Retry + logging
Supabase downtime	Lost logs	Queue writes in n8n retry logic

If I Had 2 More Days…
I would add:

Automatic retargeting list in Supabase

Full dashboard for analytics

Daily summary emails with KPIs

A/B testing for dynamic call prompts

More intelligent interest scoring (LLM-based)

Multi-language support for emails + calls



## My Favorite Part

The Gemini Key Rotation System.

Why?

It solves a real production problem

Keeps Retell calls stable

Automatically alerts on failures

Ensures 100% uptime

Clean, elegant engineering

This was the true backbone of the system — without it, the entire pipeline could fail.