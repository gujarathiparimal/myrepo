# How to get a free Gemini API key and use it in this project

The app needs one API key from Google to call the Gemini models (text, vision, embeddings, speech). The free tier needs **no credit card**.

> Google changes its website now and then, so button names may differ slightly. The idea is always the same: sign in, create a key, copy it.

## Step 1 - Create the key

1. Open **https://aistudio.google.com/apikey** in your browser.
2. Sign in with a Google account (a personal Gmail account is fine).
3. If asked, accept the terms of service.
4. Click **Create API key**.
5. Choose **Create API key in new project** (or pick an existing Google Cloud project if you have one).
6. Copy the key. It is a long text that usually starts with `AIza...`.

## Step 2 - Put the key in the project

1. In the `Source Code` folder, copy `.env.example` to a new file named `.env`:
   ```
   copy .env.example .env
   ```
2. Open `.env` in a text editor and paste your key after the equals sign (no quotes, no spaces):
   ```
   GEMINI_API_KEY=AIza...your-key...
   ```
3. Save the file.

## Step 3 - Rules for keeping it safe

- **Never share the key** (chat, email, screenshots, the demo video). Blank it in the video: do not open `.env` on camera.
- **Never commit `.env` to Git.** It is already listed in `.gitignore`. Only `.env.example` (with an empty key) is committed.
- If the key leaks, delete it on the same AI Studio page and create a new one.

## Free-tier things to know

- Free-tier content may be used by Google to improve its products. Use only sample or non-sensitive study material.
- The free tier has rate limits (requests per minute / per day). If the app says "rate limit reached", wait a minute and try again.
- Model names change over time. If you see "model not found", look at the model list in AI Studio and update `CHAT_MODEL` (and later the other model names) in `.env`.

## Quick check that the key works

After the Day 2 stories are done, uploading a *topic* (not a file) in the API docs at http://127.0.0.1:8000/docs calls Gemini. If you see a 503 `llm_not_configured` error, the key is missing or `.env` is in the wrong folder (it must sit next to `requirements.txt`).
