# Deploying CareShift-Lite to Render (free tier)

This gives you a permanent public link such as `https://careshift-lite.onrender.com` that you can
open from any device and put in your report. Nothing to install. The only typing is one command to
check the app on your own machine first.

A few things to know before you start:

- The free plan puts the app to sleep after 15 minutes with no visitors. The next visit takes about
  a minute to wake it up and shows a "spinning up" page in the meantime. That is normal.
- The free plan has no permanent disk. Every time the app restarts or wakes up, it starts from the
  built-in demo data again. Anything you typed in a previous session is gone. For a demo that is
  actually a good thing: you always get a clean set of staff, tasks and alerts.
- Render may restart a free service at any time. The signed-in session survives that, as long as
  you set `CARESHIFT_SECRET` in step 3.6.
- Each Render workspace gets 750 free instance hours per month. A sleeping service does not use
  them, so a project like this stays far below the limit.

---

## Step 1. Check the app runs on your machine (2 minutes)

1. Open the `CareShift-Lite` folder.
2. In the address bar of the folder window type `cmd` and press Enter. A black window opens in that
   folder.
3. Type `python app.py` and press Enter.
4. Open http://127.0.0.1:5000 and sign in as `supervisor` / `super123`.
5. Go back to the black window and press Ctrl+C to stop it.

If step 3 fails, fix that first. A hosted copy cannot work if the local copy does not.

---

## Step 2. Put the folder on GitHub (5 minutes, all in the browser)

GitHub is where Render reads the code from. You do not need Git or any commands.

1. Go to https://github.com and create an account, or sign in.
2. Click the **+** in the top right corner, then **New repository**.
3. **Repository name**: `careshift-lite`. Choose **Public**. Leave everything else alone. A public
   repository means anyone with the link can read the code, which is fine for a course project as
   long as no personal data goes in it.
4. Click **Create repository**.
5. On the empty repository page, click the link **uploading an existing file**.
6. Open the `CareShift-Lite` folder in File Explorer. Press **Ctrl+A** to select everything inside
   it (`app.py`, `static`, `services`, `DEPLOY.md` and the rest). Drag the selection into the
   browser page.
   - Select the files **inside** the folder, not the folder itself. If the repo ends up showing a
     single `CareShift-Lite` folder, Render will not find `app.py`, and you would have to set a
     Root Directory in step 3. Easier to get it right here.
   - Do not upload `careshift.db`, `careshift-errors.log` or `.careshift-secret` if you see them.
     They are on your machine only, and the app creates fresh ones on the server.
7. Wait until the file list finishes loading, then click **Commit changes**.

Check the repository page: `app.py` must be in the top level of the file list. That is the sign
that step 6 worked.

---

## Step 3. Create the web service on Render (5 minutes)

1. Go to https://render.com and click **Get Started**. Choose **GitHub** and approve the access
   request. This creates your Render account from your GitHub account. No payment is needed for
   the free plan.
2. In the Render dashboard click **+ New** in the top right corner, then **Web Service**.
3. The form lists your GitHub repositories. If it asks how to deploy, choose **Build and deploy
   from a Git repository**.
4. Select `careshift-lite` and click **Connect**. If the repository is not in the list, open
   **Account Settings**, scroll to **Git Deployment Credentials**, click **Add credential**, and
   give Render access to it. Then come back to the form.
5. Fill the form exactly like this:
   - **Name**: `careshift-lite` (this becomes the first part of your public link)
   - **Language**: `Python 3`
   - **Branch**: `main`
   - **Root Directory**: leave empty
   - **Build Command**: `echo no dependencies`
   - **Start Command**: `python app.py`
   - **Instance Type**: `Free`
6. Scroll to **Environment Variables** and add one:
   - **Key**: `CARESHIFT_SECRET`
   - **Value**: click **Generate** so Render fills in a random value
   This keeps people signed in across restarts. Without it the app still works, but every restart
   signs everybody out.
7. Click **Create Web Service**.

The build takes a minute or two. The log ends with `Your service is live` and the page shows a
link like `https://careshift-lite.onrender.com`. Open it and sign in as `supervisor` / `super123`.

The app prints three useful lines in the Render log at startup:

```
CareShift - Python 3.14.10 on linux
Sessions signed with: environment variable
Hosted mode: listening on 0.0.0.0:10000. The database is a local file, so demo data resets ...
```

If you see those, the deployment is healthy.

---

## Step 4. Use the link

- Put the link in your report and open it on your phone in front of your professor.
- Open it once about two minutes before the demo. That wakes the sleeping instance, so nobody
  waits during the presentation.
- Demo accounts are the same as locally: `supervisor` / `super123`, `nurse1` / `nurse123`,
  `admin` / `admin123`. Full list in `DEMO.md`.

---

## Alternative: one-click deploy with the blueprint

The folder already contains `render.yaml`. On Render, **New +** then **Blueprint**, pick the
repository, click **Apply**. Render creates the service with the right start command, health check,
Python version and a generated `CARESHIFT_SECRET` by itself. Use this if you would rather not fill
in the form in step 3.

---

## What can go wrong

| What you see | What it means | Fix |
| --- | --- | --- |
| Build fails with `Could not open requirements file` | `requirements.txt` did not get uploaded | Upload the missing files again in step 2 |
| Deploy succeeds but the page says `Not Found` or the log says `python: can't open file 'app.py'` | The files landed inside a `CareShift-Lite` folder in the repo | In Render: **Settings**, **Root Directory** = `CareShift-Lite`, then **Manual Deploy** |
| `Application failed to respond` | The start command is wrong | **Settings**, **Start Command** = `python app.py` |
| First visit hangs for about a minute | The free instance was asleep | Wait. The second visit is instant |
| Everything is slow for a moment after waking | Free plan has 0.1 CPU | Normal, it settles |
| You were signed in, then suddenly signed out | No `CARESHIFT_SECRET` was set, so a restart changed the key | Add the variable in step 3.6 and redeploy |
| Data you typed earlier is gone | Free plan has no permanent disk | Expected. The app reseeds demo data |
| Login says the account is deactivated | `nurse8` / Laila is deliberately deactivated in the demo data | Sign in as `supervisor` and activate her, or use another account |
| You lost the link | | Render dashboard, open the service, the link is at the top |

Render also keeps a log stream per service. If the page shows a CareShift error with a reference
code, the full traceback is in that log.
