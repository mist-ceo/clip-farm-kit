# Clip Farm Kit

`/clip-farm` turns your long YouTube videos into Instagram reels. It downloads your videos, reads what you say, picks the moments that stand on their own, writes a hook for each one and renders every clip twice with captions synced to your voice, so you can split test the two looks.

![Crop and fit versions of the same clip](images/04-crop-vs-fit.png)

- **crop (vertical):** the video fills the screen and follows you, with your hook in a black bar on top so it never covers your face.
- **fit (full frame):** your whole frame, guitar neck and all, with the hook above it and captions under it.

It runs on YOUR Mac (or your editor's). Nothing gets posted for you: you get the files and a review sheet, you post them.

## Before you start (5 minutes, saves an hour)

- A Mac. Any Mac from the last 5 years works. About 5 GB free disk space.
- **A paid Claude plan, Pro at $20 a month at minimum** (claude.ai/upgrade). The free plan has no Code tab, so nothing here works without it.
- Your YouTube channel link.
- 30 to 45 minutes with nothing else open for the install.

## Install (once)

Do the steps in this order. Each one has the mistake people make on it.

**1. Apple's developer tools (do this FIRST).** The kit needs git, Python and Apple's swift tools, and a fresh Mac only has stand-ins that pop up an installer when something asks for them.
   - Open Terminal (Cmd+Space, type Terminal) and run: `xcode-select --install`
   - A window appears asking you to install. Click **Install** and accept the license. It is about 1 GB and takes 5 to 15 minutes.
   - The window can hide behind other windows, check the Dock for a new icon. If nothing appears after a minute, close Terminal, open it again and rerun the command.
   - Done when `xcode-select -p` prints a folder path. Do not go on before that.

**2. Homebrew (installs the video tools).** Go to [brew.sh](https://brew.sh), copy the line under "Install Homebrew", paste it into Terminal and press Enter.
   - It asks for your Mac password. Type it and press Enter: nothing shows while you type, that is normal.
   - At the end it prints "Next steps" with two or three lines to run. Copy and run those too, or Terminal won't find brew.
   - Done when `brew --version` prints a version number.

**3. Claude app, Code tab.** The red boxes in the pictures are what you click.

   **3a. Download and sign in.** Go to claude.com/download, click **Download for macOS**, open the file, drag Claude into Applications, open it and sign in.

   ![Download for macOS](images/01-download-claude.png)

   **3b. Open the Code tab and start a new session.** Click the **`</>`** icon at the top left of the app (the second icon), then click **New**. A normal Chat cannot run anything on your computer, so pasting the GitHub link into a chat does nothing useful.

   ![Code tab and New](images/02-code-tab-and-new.png)

   **3c. Choose Local and your folder.** Under the message box click the environment dropdown (it shows a cloud and says Auto) and pick **Local**. Then click **Open folder** and choose a folder. If you have none, create a folder called Claude on your Desktop first and pick it. Click **Trust** or **Allow** when it asks.

   ![Pick Local in the dropdown](images/03-choose-local.png)

   - If it keeps asking you to sign in, you used a different email than the one on your Claude account. Log out and in with the right one.

**4. The kit.** Paste this into the Code tab, with the repo link you were sent at the end:

   > Clone this public GitHub repo into my home folder with git and run its setup.sh. The repo:

   - The first run downloads the video tools and a speech model (about 470 MB). Give it 5 to 15 minutes.
   - It ends with "Done. Type /clip-farm check in Claude to start." Anything marked MISSING tells you what to fix in one line.
   - If Claude downloads it as a zip instead, updates will never work. Paste: "Replace my clip-farm-kit folder with a proper git clone of the same repo, then run setup.sh."

**5. Check.** Open a new session and type `/clip-farm check`. Every line should say ok. Fix anything MISSING and run it again.

**6. First run.** Type `/clip-farm` and paste your YouTube channel link. The first time it asks for your Instagram handle and who your clients are, in one message. Then it takes your 4 newest videos.

## Every week

Type `/clip-farm latest`. It skips videos it already did, cuts the new ones and gives you:

| Where | What |
|---|---|
| `~/ClipFarm/<handle>/<video>/clips/crop/` | The vertical versions |
| `~/ClipFarm/<handle>/<video>/clips/fit/` | The full frame versions |
| `~/ClipFarm/<handle>/<video>/review.md` | Every clip: the hook, where it comes from, what you say in it, anything to double check |
| `~/ClipFarm/<handle>/<video>/sheet.jpg` | 3 frames of every clip, to check them in 10 seconds |

To clip one video only, type `/clip-farm` and paste the video link.

## The split test

Post the crop version of a clip one day and the fit version of a different clip the next, same time of day, and swap the next week. After 2 weeks compare the average views and comments of each look and keep the winner. Add your music in the Instagram app if you want it, the files come without music.

## Rules the kit follows

- Every clip starts on its strongest line and ends right after the point lands. No intros, no sign-offs, no "link in the description".
- Every clip has a hook on screen for the whole clip: short, in your words, no commas.
- Captions follow your voice word by word, in one fixed spot.
- It only ever downloads YOUR channel.

## If something breaks

| What you see | What to do |
|---|---|
| Claude says python3, git or swift is missing | Step 1 is not finished. Wait for the installer, check `xcode-select -p` prints a path, then run setup.sh again. |
| setup.sh says MISSING Homebrew | Do step 2, including the "Next steps" lines it prints at the end, then run setup.sh again. |
| No Code tab in the Claude app | You are on the free plan. Upgrade to Pro ($20 a month) or higher on the same email, then restart the app. |
| Pasting the repo link into a chat does nothing | You are in Chat. Use the Code tab with a local folder chosen (step 3). |
| A video won't download | YouTube changed something. Run setup.sh again (it updates the downloader) and retry. |
| Captions are a beat late or early on a clip | review.md lists the moments it wasn't sure about. Tell Claude which clip and the second it's off, it re-cuts it. |
| The crop version cuts you off | Ask Claude to re-cut that clip with the fit layout, or to move the start. |

## Updates

Paste this into the Code tab now and then: "Run setup.sh in my clip-farm-kit folder." It pulls the latest version.

Caption font: Instrument Sans, SIL Open Font License.
