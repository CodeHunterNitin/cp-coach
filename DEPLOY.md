# Put CP Coach online for free

You'll end up with one link, like `https://cp-coach-abcd.onrender.com`, that works from any device.
You don't need Python, Node or Terminal on your Mac for this.

It uses three free accounts:

| Service | What it does | Cost |
|---|---|---|
| **GitHub** | stores the code | free |
| **Neon** | a free Postgres database that keeps your CSES ticks and history | free (0.5 GB, plenty) |
| **Render** | runs the app | free |

It takes about 15 minutes. Button names below were correct when this was written, but websites
change, so look for something similar if a label is slightly different.

---

## Step 1: Put the code on GitHub (5 min)

1. Unzip `cp-coach.zip`. You get a folder with `backend`, `frontend`, `Dockerfile`, `render.yaml`,
   `README.md` and `DEPLOY.md` in it.
2. Go to https://github.com and sign up (or log in).
3. Click the **+** at the top right, then **New repository**.
   - Repository name: `cp-coach`
   - Leave it **Public** (Render's free plan reads public repos most easily; Private also works).
   - Don't tick any of the "Add a README / .gitignore / license" boxes.
   - Click **Create repository**.
4. On the empty repo page, click the link **uploading an existing file**.
5. Open the unzipped folder in Finder, select **everything inside it** (Cmd+A), and drag it onto
   the GitHub page. Use **Chrome**, which uploads folders reliably.
6. Wait until every file is listed, then click **Commit changes** at the bottom.

Check: the repo page should now show `backend`, `frontend`, `Dockerfile` and `render.yaml`
at the top level. If you only see one folder called `cp-coach`, you dragged the folder itself
instead of what's inside it. Delete the repo (Settings → bottom of the page) and redo step 5.

> Rather not do this part? Create the empty repo (step 3), tell Claude its name, and connect
> GitHub at https://claude.ai/connect-github. Claude can then push the code for you.

## Step 2: Create the free database (3 min)

Without this the app still works, but Render's free plan wipes its disk every time the app
restarts or sleeps, so your CSES ticks and Progress history would keep disappearing.

1. Go to https://neon.tech and sign up. **Continue with GitHub** is quickest.
2. Create a project:
   - Project name: `cp-coach`
   - Region: pick the one closest to you (also note it, Render will ask you for a region too).
   - Click **Create project**.
3. On the project dashboard, click **Connect** (or find "Connection string").
4. Copy the connection string. It looks like
   `postgresql://neondb_owner:AbC123...@ep-something.aws.neon.tech/neondb?sslmode=require`
   Keep it somewhere for a minute. It's a password, so don't share it.

## Step 3: Run the app on Render (5 min + ~5 min build)

1. Go to https://render.com and click **Get Started**, then sign up **with GitHub**.
   If asked which repositories Render may see, allow `cp-coach` (or all).
2. In the Render dashboard click **+ New** → **Web Service**.
3. Pick your `cp-coach` repository and click **Connect**.
4. Fill in the form:
   - **Name:** `cp-coach` (this becomes part of your link)
   - **Region:** the one closest to your Neon region
   - **Language / Runtime:** `Docker` (Render should pick this by itself because of the Dockerfile)
   - **Branch:** `main`
   - **Instance Type:** **Free**
5. Under **Environment Variables**, click **Add Environment Variable**:
   - Key: `DATABASE_URL`
   - Value: paste the Neon connection string from step 2
6. Optional but nice: under **Advanced**, set **Health Check Path** to `/api/health`.
7. Click **Deploy Web Service**.

The first build takes about 5 minutes. When the log ends with `Application startup complete` and
the status turns **Live**, click the link at the top of the page (`https://cp-coach-xxxx.onrender.com`).
Enter your Codeforces handle and you're done.

---

## Good to know

- **It naps.** On the free plan, Render puts the app to sleep after 15 minutes with no visitors.
  The next visit takes about a minute to wake it, then it's fast again. Your data is safe in Neon.
- **First load of a handle takes ~10 seconds.** Codeforces only allows one request every 2 seconds.
- **Updating the app later:** change files on GitHub (or have Claude push changes) and Render
  rebuilds and redeploys by itself.
- **Free limits:** Render's free plan gives 750 hours a month, enough for one app running all
  month. Neon's free plan gives 0.5 GB of storage, and CP Coach uses a few MB.
- **No database?** If you skip step 2 and leave `DATABASE_URL` out, the app uses a local SQLite file
  instead. Everything works, but ticks and history reset whenever Render restarts the app.

## Something went wrong?

| What you see | What to do |
|---|---|
| Build fails with "Dockerfile not found" | The files are inside a subfolder on GitHub. See the check at the end of step 1. |
| App shows "Can't reach the CP Coach backend" | The service is still waking up or deploying. Wait a minute and reload. |
| Log shows `password authentication failed` or `could not translate host name` | The `DATABASE_URL` value is wrong. In Render, open your service → **Environment**, paste the Neon string again (all of it), and save. Render redeploys by itself. |
| "Codeforces is unavailable" | Codeforces itself is down or busy. Try again in a few minutes. |
