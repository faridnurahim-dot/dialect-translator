# Git and GitHub guide for our team

Written for complete beginners on **Windows**. Mac notes are marked 🍎.

Type the commands in the **VS Code terminal** (menu **Terminal → New Terminal**). Lines starting with `#` are notes, don't type them. Replace anything in `<angle brackets>` with your own value, and remove the brackets.

---

## Part 0: Words you need to know

| Word | Meaning |
|---|---|
| **Repository (repo)** | The project folder that Git tracks. There is a copy on GitHub and a copy on each laptop. |
| **Commit** | A saved snapshot of your changes, with a short message. You can always go back to it. |
| **Push** | Send your commits from your laptop up to GitHub. |
| **Pull** | Bring other people's commits from GitHub down to your laptop. |
| **Branch** | Your own separate line of work. You change things there without breaking `main`. |
| **main** | The main branch. It should always work. Nobody works on it directly. |
| **Pull request (PR)** | A request on GitHub to merge your branch into `main`. A teammate checks it first. |
| **Merge conflict** | Two people changed the same lines. Git asks you to choose what to keep. |
| **Clone** | Download a repo from GitHub to your laptop for the first time. |

---

## Part 1: Leader only, one time setup (Biyu)

### Step 1.1: Install Git

1. Go to https://git-scm.com/downloads and download **Git for Windows**.
2. Run the installer. Click **Next** on every screen, except these two:
   - *"Choosing the default editor used by Git"*: pick **Use Visual Studio Code as Git's default editor**.
   - *"Adjusting the name of the initial branch"*: pick **Override the default branch name** and type `main`.
3. **Close VS Code completely and open it again** (so it finds Git).
4. In the VS Code terminal, check it works:
   ```
   git --version
   ```
   You should see something like `git version 2.xx`. If you see *"not recognized"*, restart your laptop and try again.

🍎 Mac: open Terminal and type `git --version`. If Git is missing, macOS offers to install it. Click **Install**.

### Step 1.2: Tell Git who you are (one time per laptop)

Use the **same email as your GitHub account**:

```
git config --global user.name "<Your Name>"
git config --global user.email "<email you use on GitHub>"
git config --global init.defaultBranch main
```

Check: `git config --global --list`

### Step 1.3: Put the starter files in a folder

1. Download `kelantan-translator.zip`.
2. Right click it → **Extract All…** → choose a simple place, e.g. `C:\Users\<you>\Documents\`.
3. Open the extracted folder. **Make sure the folder you will use has `README.md`, `backend`, `docs` and `frontend` directly inside it.** Windows sometimes makes a folder inside a folder (`kelantan-translator\kelantan-translator\`). If so, use the inner one.
4. In VS Code: **File → Open Folder…** → select that `kelantan-translator` folder.
5. Open the terminal (**Terminal → New Terminal**). The line should end with `...\kelantan-translator>`.

> ⚠️ Don't put the project inside OneDrive, Google Drive or Dropbox folders. Sync apps can break Git. `Documents` is fine **only if** OneDrive is not syncing it. If unsure, use `C:\projects\kelantan-translator`.

### Step 1.4: Test that the backend runs (before committing)

```powershell
cd backend
python -m venv venv
venv\Scripts\activate
```

You should now see `(venv)` at the start of the terminal line.

> If you get a red error *"running scripts is disabled on this system"*, run this once, then try `venv\Scripts\activate` again:
> ```
> Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
> ```
> Type `Y` and press Enter if it asks.

Then:

```powershell
pip install -r requirements.txt
copy .env.example .env
uvicorn main:app --reload
```

Open http://127.0.0.1:8000/docs in Chrome. Click **POST /api/translate** → **Try it out** → put `{"text": "Demo nok gi mano?", "direction": "kel_to_std"}` → **Execute**. You should see `"translation": "awak hendak pergi mana"`.

Stop the server with **Ctrl + C** in the terminal. Then go back to the main folder:

```
cd ..
```

🍎 Mac: `python3 -m venv venv`, `source venv/bin/activate`, `cp .env.example .env`.

### Step 1.5: First commit

Make sure you are in the main `kelantan-translator` folder (not `backend`):

```
git init
git status
```

`git status` shows a red list of files. **Check carefully:**
- ✅ You should see `.gitignore`, `README.md`, `PROJECT_CONTEXT.md`, `backend/`, `docs/`, `frontend/`.
- ❌ You must **NOT** see `venv`, `.env` (without `.example`) or `__pycache__`. If you see them, `.gitignore` is missing or in the wrong folder. Stop and fix that first.

Then:

```
git add .
git commit -m "Initial backend starter: FastAPI, dictionary, AI module"
```

(`git add .` means "add everything in this folder". The dot matters.)

### Step 1.6: Connect to GitHub and push

1. Open your empty repo on GitHub. Click the green **Code** button and copy the **HTTPS** link. It looks like `https://github.com/<your-username>/<repo-name>.git`
2. In the terminal:
   ```
   git remote add origin <paste the link>
   git branch -M main
   git push -u origin main
   ```
3. The first time, a window pops up asking you to sign in to GitHub. Choose **Sign in with your browser** and approve. (Git remembers this, so you only do it once.)
4. Refresh the GitHub page. You should see all the files. 🎉

> **If push fails with "rejected… fetch first"**: your GitHub repo was not empty (e.g. you ticked "Add a README" when creating it). Fix it with:
> ```
> git pull origin main --allow-unrelated-histories
> ```
> If VS Code opens a message editor, save and close it. If it says there are conflicts, see Part 5. Then `git push -u origin main` again.

> **If you see "remote origin already exists"**: run `git remote set-url origin <link>` instead of `git remote add`.

### Step 1.7: Add your 3 teammates

1. On the GitHub repo page, click **Settings** (top right of the repo, the gear icon).
2. Left menu: **Collaborators** (you may need to type your password again).
3. Click **Add people**, type a teammate's GitHub username or email, pick them, click **Add … to this repository**.
4. Do this for all 3 teammates.
5. Each teammate gets an **email invite**. They must click **Accept invitation** (or open `https://github.com/<your-username>/<repo-name>/invitations`). Until they accept, they cannot push.

### Step 1.8 (recommended): Fill in the team table

Edit the **Team** table in `README.md` with real names. This is also good practice: do it on a branch using Part 3 below.

---

## Part 2: Teammates, one time setup

Each of the 3 teammates does this once:

1. Install Git (Step 1.1) and VS Code + Python + Node.js.
2. Tell Git who you are (Step 1.2).
3. Accept the GitHub invitation from the email.
4. Make a folder for projects, e.g. `C:\projects`. In VS Code: **File → Open Folder** → `C:\projects`. Open the terminal and run:
   ```
   git clone https://github.com/<leader-username>/<repo-name>.git
   ```
   This creates a `<repo-name>` folder with all the files.
5. **File → Open Folder** → open that new folder.
6. Set up the backend (same as Step 1.4):
   ```powershell
   cd backend
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   uvicorn main:app --reload
   ```
   Check http://127.0.0.1:8000/docs works, then **Ctrl + C** and `cd ..`

> `venv` and `.env` are **not** on GitHub (on purpose). Everyone creates their own. The AI key is shared privately (e.g. WhatsApp to each member), **never** in GitHub and **never** pasted into an AI chat.

---

## Part 3: Daily workflow (everyone, every day)

The golden rule: **never work directly on `main`. Always work on your own branch, then make a pull request.**

### The cycle

```
1. Update main   →  2. Make a branch  →  3. Code  →  4. Commit
       ↑                                                  ↓
8. Back to main  ←  7. Merge on GitHub ←  6. Pull request ← 5. Push
```

### 1. Start of the day: get the newest code

```
git checkout main
git pull
```

### 2. Make a new branch for ONE task

Name it `<your-name>/<what-you-do>`, lowercase, with dashes, no spaces:

```
git checkout -b aisyah/add-greeting-words
```

Check which branch you are on any time with `git branch` (the one with `*`). VS Code also shows it in the bottom left corner.

### 3. Write code, and test it

Run the backend and make sure it still works before you commit.

### 4. Commit (save a snapshot), often

```
git status
git add .
git commit -m "Add 20 greeting words to dictionary"
```

- Look at `git status` before `git add .` so you don't add a file by mistake.
- Commit messages: short, say **what** you did. Good: `"Add mic button"`. Bad: `"update"`, `"asdf"`.
- Commit small and often. **Always commit before asking AI to make a big change**, so you can undo it.

### 5. Push your branch to GitHub

The first push of a new branch:

```
git push -u origin aisyah/add-greeting-words
```

After that, on the same branch, just `git push`.

### 6. Open a pull request (PR)

1. Go to the repo on GitHub. A yellow box appears: **"aisyah/add-greeting-words had recent pushes" → Compare & pull request**. Click it.
   (Or: **Pull requests** tab → **New pull request** → base: `main`, compare: your branch.)
2. Write a title and a short description: what you changed and how to test it.
3. On the right, under **Reviewers**, pick a teammate.
4. Click **Create pull request**.
5. Tell the team in your group chat.

### 7. Review and merge

- **The reviewer**: open the PR → **Files changed** tab → read the changes. Leave a comment if something looks wrong. If good: **Review changes → Approve**.
- **The author** (after approval): click **Merge pull request → Confirm merge**, then **Delete branch**.
- If GitHub says **"This branch has conflicts"**, see Part 5.

### 8. After the merge, go back to main

```
git checkout main
git pull
git branch -d aisyah/add-greeting-words
```

Then start again at step 2 with a new branch for your next task.

### Keeping your branch up to date (if your task takes more than a day)

Other people's work gets merged into `main` while you work. Bring it into your branch:

```
git checkout main
git pull
git checkout <your-branch>
git merge main
```

Fix any conflicts (Part 5), then `git push`.

### Using VS Code buttons instead of commands (optional)

The **Source Control** icon on the left (looks like a branch) can do the same things: type a message and click **Commit**, then **Sync Changes** to push and pull. The branch name in the bottom left corner lets you switch or create branches. Commands are easier to follow in this guide, so learn them first.

---

## Part 4: Team rules that prevent most problems

1. **One task = one branch = one PR.** Keep PRs small (finish in hours, not days).
2. **Pull `main` every morning** before starting.
3. **Split work by file** so two people rarely edit the same file at the same time. Suggested split:
   - Leader: `backend/main.py`, `translator.py`, `llm.py`
   - Member 2: `frontend/`
   - Member 3: `backend/data/` (dictionary, examples, test set)
   - Member 4: voice (frontend mic code, agreed with Member 2), `evaluate.py`, pitch
4. **Tell the group before** you edit a file someone else "owns".
5. **Never commit** `.env`, API keys, passwords, `venv/` or `node_modules/`.
6. **Don't push to `main` directly.** Always a PR.
7. Before the demo day: everyone pulls `main` and tests the full app.

---

## Part 5: Merge conflicts (don't panic)

A conflict happens when two people change **the same lines** of the same file. Git doesn't know which one to keep, so it asks you.

### What it looks like

After `git merge main` or `git pull`, you see `CONFLICT (content): Merge conflict in backend/data/kelantan.json`. Inside the file:

```
<<<<<<< HEAD
  {"dialect": "gapo", "standard": "apa", "type": "word", "verified": true},
=======
  {"dialect": "gapo", "standard": "apa", "alt": ["apakah"], "type": "word", "verified": false},
>>>>>>> main
```

- Between `<<<<<<<` and `=======`: **your** version.
- Between `=======` and `>>>>>>>`: **the other** version.

### How to fix it in VS Code

1. Open the **Source Control** panel. Files with conflicts are under **Merge Changes** with a `!`.
2. Open the file. Above each conflict, VS Code shows small buttons:
   **Accept Current Change** (yours) | **Accept Incoming Change** (theirs) | **Accept Both Changes**.
3. Pick the right one, or edit by hand so the final text is correct. Make sure **all** `<<<<<<<`, `=======`, `>>>>>>>` lines are gone.
4. For JSON files: check the commas! Every entry ends with `,` except the last one.
5. Save the file, test that the app still runs, then:
   ```
   git add .
   git commit -m "Resolve merge conflict in kelantan.json"
   git push
   ```

If you are not sure what to keep, **ask the person who wrote the other change**. If everything is a mess and you want to cancel the merge and go back to before it:

```
git merge --abort
```

### Conflicts on GitHub (in a pull request)

If the PR says **"This branch has conflicts that must be resolved"**, fix them on your laptop (easier than on the website):

```
git checkout main
git pull
git checkout <your-branch>
git merge main
```

Fix as above, commit, `git push`. The PR updates by itself.

---

## Part 6: Quick fixes / cheat sheet

| I want to… | Command |
|---|---|
| See what changed | `git status` |
| See exact line changes | `git diff` |
| See history | `git log --oneline` (press `q` to exit) |
| Undo changes to one file (not committed yet) | `git restore <file>` |
| Undo ALL changes since the last commit ⚠️ | `git restore .` |
| Unstage a file I added by mistake | `git restore --staged <file>` |
| Fix the message of my last commit (not pushed yet) | `git commit --amend -m "new message"` |
| Switch branch | `git checkout <branch>` |
| List branches | `git branch` |
| Save unfinished work to switch branch | `git stash`, later `git stash pop` |

### Common errors

| Error | Fix |
|---|---|
| `'git' is not recognized` | Restart VS Code (or the laptop) after installing Git. |
| `Please tell me who you are` | Do Step 1.2. |
| `failed to push… rejected… fetch first` | Someone pushed first. `git pull`, fix conflicts if any, then `git push`. |
| `Your local changes would be overwritten` when switching branch or pulling | Commit your work first (or `git stash`). |
| `Permission denied` / `403` on push | You haven't accepted the collaborator invite, or you signed in with the wrong GitHub account. |
| `fatal: not a git repository` | You are in the wrong folder. `cd` to the project folder. |
| `src refspec main does not match any` | You haven't committed anything yet. Do `git add .` and `git commit` first. |
| Terminal stuck in a screen with `~` or `:` | Press `q`. If a text editor opened for a merge message, save and close the tab. |

### 🚨 If someone pushed an API key by accident

Deleting the file is **not** enough, it stays in the history. **Immediately revoke/delete that key** in the provider's website and create a new one. Then tell the team.
