# Push this repo to another GitHub account

Follow these steps to put this project on a **second** GitHub account (e.g. a work or alt account).

---

## 0. Set your Git identity (one-time, if not already set)

Git needs a name and email for commits. Use the ones for the GitHub account you’re pushing to:

```bash
git config --global user.name "Your Name"
git config --global user.email "your-email@example.com"
```

If you want this only for **this repo** (e.g. for the other account), omit `--global` and run the same commands inside the `trm` folder.

Then make the first commit (if you haven’t yet):

```bash
cd c:\Users\mishr\Desktop\trm
git add -A
git commit -m "Initial commit: TRM Labs scam detection agent"
```

---

## 1. Create a new repo on GitHub (with the other account)

1. Log in to **GitHub with the account** you want to use (the “other” account).
2. Click **New repository** (or go to https://github.com/new).
3. Name it (e.g. `trm-scam-agent`), set it to **Private** if you like.
4. **Do not** add a README, .gitignore, or license (this project already has them).
5. Click **Create repository**.
6. Copy the repo URL. It will look like:
   - **HTTPS:** `https://github.com/YOUR-USERNAME/REPO-NAME.git`
   - **SSH:** `git@github.com:YOUR-USERNAME/REPO-NAME.git`

---

## 2. Add that repo as remote and push

Open a terminal in this folder (`trm`) and run:

```bash
# Add the repo from your other account as "origin"
git remote add origin https://github.com/YOUR-USERNAME/REPO-NAME.git

# Rename branch to main (GitHub default)
git branch -M main

# Push
git push -u origin main
```

Replace `YOUR-USERNAME` and `REPO-NAME` with the values from step 1.

---

## 3. Log in as the other account when Git asks

- **HTTPS:** When you run `git push`, Git will ask for username and password.
  - Username: your **other** GitHub username.
  - Password: use a **Personal Access Token** (GitHub no longer accepts account password).
    - GitHub → Settings → Developer settings → Personal access tokens → Generate new token.
    - Give it `repo` scope and use it as the password when prompted.

- **SSH (if you use a second key for this account):**
  1. Generate a separate SSH key for the other account:  
     `ssh-keygen -t ed25519 -C "other-account@email.com" -f ~/.ssh/id_ed25519_github_other`
  2. Add the **public** key to the other GitHub account (Settings → SSH and GPG keys).
  3. In this repo, set the remote to use that key. Edit `~/.ssh/config` (create if needed):

     ```
     Host github-other
         HostName github.com
         User git
         IdentityFile ~/.ssh/id_ed25519_github_other
     ```

  4. Then use this remote instead:
     ```bash
     git remote add origin git@github-other:YOUR-USERNAME/REPO-NAME.git
     git branch -M main
     git push -u origin main
     ```

---

## 4. If "origin" already exists

If this folder already had a remote named `origin`, either:

- **Replace it:**
  ```bash
  git remote remove origin
  git remote add origin https://github.com/YOUR-OTHER-USERNAME/REPO-NAME.git
  git push -u origin main
  ```

- **Or use another name** (e.g. `other-account`):
  ```bash
  git remote add other-account https://github.com/YOUR-OTHER-USERNAME/REPO-NAME.git
  git push -u other-account main
  ```

---

After this, the repository will be on your other GitHub account. You can share the repo (or a zip) with your friend from there.
