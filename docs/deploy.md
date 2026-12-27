# Deploying Jobviously for free

This guide is for anyone who wants to host their own copy of Jobviously. Start by forking the repository on GitHub,
because both hosting services deploy from a repository in your own account.

The backend runs on **Render** (free web service, built from `backend/Dockerfile`) and the frontend on
**Cloudflare Pages**. Both are connected to the fork, so every push to its `main` branch
redeploys the app.

Four things shape how a free deployment behaves:

1. **The backend sleeps** after about 15 minutes without visits and takes around a minute to wake. The app shows
   "Starting Jobviously…" while it waits.
2. **Files do not survive.** Render's free tier has no persistent disk, so a local SQLite file is wiped when the
   server sleeps or redeploys. The data therefore goes into **Turso**, a free SQLite database in the cloud (step 2).
   Without Turso the app still works: each browser keeps a copy of its user's data and puts it back automatically
   (except the uploaded resume layout).
3. **Memory is tight.** A free instance has 512 MB. Reading a scanned resume and building a PDF are the heaviest
   steps, so allow only one at a time (`MAX_HEAVY_JOBS=1` below). Step 7 explains how to check memory use.
4. **The Gemini key is the thing worth protecting.** Use a key from a project with **no billing attached**, so it can
   never cost money, and keep `AI_DAILY_LIMIT` below the daily quota shown for it in Google AI Studio.

## 1. Gemini key

In [Google AI Studio](https://aistudio.google.com/), create an API key in a project that has no billing. Note the
free-tier terms in the [README](../README.md#privacy-limits-and-googles-free-tier-terms): they apply to everyone who
uses the deployed app.

Free-tier quotas are per project, so use a project **only for this deployment**. Otherwise local testing uses up the
requests that visitors need. The strongest models allow only about 20 requests a day; the Lite model allows
about 500. Check the current numbers on the AI Studio "Rate limits" page and set the values in step 3 below them.

## 2. Database on Turso

1. In the [Turso dashboard](https://app.turso.tech), create a database in the region closest to your Render server.
   Every query travels between the two, so distance makes the app slower.
2. Copy its URL (it starts with `libsql://`).
3. Create a token for it with read and write access. Choose one that does not expire, or note the date: once it
   expires, the app can no longer read or save anything.

Resumes are personal data. Anyone with the token can read all of them, so paste it only into Render.

## 3. Backend on Render

1. Render dashboard → **New → Web Service** → connect your GitHub account and choose the forked repo.
2. Settings:
   - **Language:** Docker
   - **Branch:** `main`
   - **Root Directory:** `backend` (the Dockerfile is `backend/Dockerfile`)
   - **Region:** the one closest to the expected users
   - **Instance type:** Free
   - **Health Check Path:** `/api/health`
3. **Environment variables** (Advanced):

   | Name | Value |
   | --- | --- |
   | `GEMINI_API_KEY` | your key |
   | `TURSO_DATABASE_URL` | the database URL from step 2 |
   | `TURSO_AUTH_TOKEN` | the database token from step 2 |
   | `ALLOWED_ORIGINS` | your Cloudflare Pages address, set in step 5 (for now `http://localhost:5173`) |
   | `MAX_HEAVY_JOBS` | `1` |
   | `GEMINI_MODEL` | `gemini-3.5-flash-lite` (the model with the biggest free daily quota) |
   | `GEMINI_FALLBACK_MODELS` | `gemini-3.6-flash,gemini-3.8-flash` (tried in this order if the first one fails) |
   | `AI_DAILY_LIMIT` | a little below your key's daily quota (the default is 150; 100 works for Lite) |
   | `RATE_AI_PER_HOUR` | `8` (AI requests per visitor per hour; the default is 30) |
   | `TRUSTED_PROXY_HOPS` | leave out for now, set in step 6 (it ends up as `3` on Render) |

   Render does not read a local `.env` file. A setting that is missing here uses the built-in default, so
   add every value that should differ from it (especially the Gemini model names).

   You do not need to set `PORT`: Render sets it and the container follows it.
4. **Create Web Service.** The first build is slow (about 5 to 10 minutes): it downloads Tectonic and the LaTeX
   packages. When it is live, open `https://<your-service>.onrender.com/api/health`. You should see
   `{"status":"ok","app":"Jobviously"}`. The API docs are at `/docs`.

## 4. Frontend on Cloudflare Pages

1. Cloudflare dashboard → **Workers & Pages → Create → Pages → Connect to Git** → choose the forked repo.
2. Settings:
   - **Project name:** this becomes the address (`<name>.pages.dev`), so pick it carefully
   - **Production branch:** `main`
   - **Framework preset:** None
   - **Build command:** `npm ci && npm run build`
   - **Build output directory:** `dist`
   - **Root directory (advanced):** `frontend`
3. **Environment variables** (production):

   | Name | Value |
   | --- | --- |
   | `VITE_API_BASE_URL` | `https://<your-service>.onrender.com` (no trailing slash) |
   | `NODE_VERSION` | `24` |

   `VITE_` values are public: they end up in the page. Never put a key there.
4. **Save and Deploy.** The build also type-checks the tests, which read `docs/openapi.json` from the repo, so
   build from the whole repository (the settings above do that).

## 5. Let the frontend call the backend

Back in Render → your service → **Environment**, set `ALLOWED_ORIGINS` to exactly your Pages address, for example
`https://<name>.pages.dev` (no trailing slash, no path). Save. Render redeploys.

Open your Pages address. The status line should say "Connected to the server". If it says "Can't reach the server"
right after a quiet period, wait a minute and press **Check again**.

## 6. Set TRUSTED_PROXY_HOPS (so the rate limits see real visitors)

The limits count requests per visitor address. Behind Render's proxies, the real address is in the
`X-Forwarded-For` header, but a visitor can add fake entries to it, so the app trusts only the entries added by
*your own* proxies, counted from the right. You need the right count for Render.

1. Find your own public address (search "what is my IP").
2. Run, with your service address:
   ```bash
   curl -s -H "X-Forwarded-For: 6.6.6.6" https://<your-service>.onrender.com/api/client-address
   ```
3. Look at `forwarded_for` in the answer and find **your own address** in it. Count its position from the right:
   if it is the last entry, use `TRUSTED_PROXY_HOPS=1`; if there is one more entry after it, use `2`; if there are
   two more, use `3`. On Render the answer looks like `6.6.6.6, <your address>, <Cloudflare address>, <Render
   address>`, so the value is `3`: Cloudflare and Render each add one entry.
4. Set it in Render, wait for the redeploy, run the command again, and check that `address` is **your** address and
   not `6.6.6.6` or a Render or Cloudflare address.

If the right value is unclear, leave it at `0`: all visitors then share one set of limits, which is safe but strict.
Do not leave the variable in Render with an empty value; delete it instead.

## 7. First checks

- Import a resume, add a job, tailor, and download the PDF.
- Import a photo or a scan of a resume. This is the heaviest step. In Render → **Events** and **Logs**, look for
  "out of memory"; if it happens, lower the load (for example, turn OCR off for the demo or keep `MAX_HEAVY_JOBS=1`).
- Wait 20 minutes, open the site again, and confirm your data is still there. To be sure it comes from Turso and
  not from the browser's copy, check that the message "Your data was put back" does **not** appear.
- Open the Privacy page and try **Delete all my data** with a throwaway profile.

## Notes

- Every push to `main` redeploys both sides. Data saved in Turso is not affected.
- Preview deployments from other branches get other addresses that `ALLOWED_ORIGINS` does not list, so they cannot
  call the backend. Turn previews off in Pages or add those addresses to the setting (comma-separated).
- To avoid cold starts, or to keep the data on your own server, the same Dockerfile runs on any host with a disk,
  for example a small VM. Put a persistent volume at `/data`.