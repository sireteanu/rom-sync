# Rom Sync user guide

This guide walks you through using Rom Sync day to day: choosing what to download, keeping it up
to date. For the technical reference, see the [README](../README.md).

- [1. Install and open it](#1-install-and-open-it)
- [2. Scan the site](#2-scan-the-site)
- [3. Choose what to keep](#3-choose-what-to-keep)
- [4. Sync](#4-sync)
- [5. Watching progress](#5-watching-progress)
- [6. Clean up files you no longer sync](#6-clean-up-files-you-no-longer-sync)
  - [Check the folder after changing files yourself](#check-the-folder-after-changing-files-yourself)
- [7. Settings](#7-settings)
- [8. Keep it up to date automatically](#8-keep-it-up-to-date-automatically)
- [9. Restart, shut down and update](#9-restart-shut-down-and-update)
- [10. RomM](#10-romm)
- [11. Troubleshooting](#11-troubleshooting)

---

## 1. Install and open it

**On Unraid** (recommended), follow [Install → Unraid](../README.md#unraid-docker-compose-manager---recommended)
in the README: add a Compose Manager stack, paste the compose file, click **Compose Up**, and turn on
**Autostart**. Then open `http://YOUR-SERVER:8484/` (or click the container's icon → **WebUI**).

**On Windows**, double-click `start.bat`. The first start takes a minute; then your browser opens
`http://localhost:8484/`.

At the top of the page you'll see **Rom Sync** and the version you're running (for example
`v1.2.7`). Click the version to read what changed in it.

## 2. Scan the site

The first time, the page asks you to scan. Click **Scan site**. Rom Sync reads every folder
listing on lolroms.com - **no files are downloaded** - and builds a catalog of every folder and file
with its date and size. It takes a few minutes; you can watch it in the Activity panel.

Scan again whenever you want to see new folders (or let the schedule do it, see section 8). A
folder that couldn't be read is shown in red; hover over it to see why.

## 3. Choose what to keep

The tree shows every folder with:

| Column | Meaning |
|---|---|
| Folder | Click the name or the arrow to open it |
| Files / Size | Everything below this folder |
| Updated | The newest file's date on the website |
| Synced | How much of it you already have |

Click a column header to sort by it; click again for the other direction, a third time for name
order. The search box finds folders by name. The ☰ button at the end of a row lists the files in
that folder.

**Tick boxes**

- ✅ **Tick a folder** to keep everything in it, including subfolders - and any folders the site
  adds there later.
- **Untick a subfolder** inside a ticked folder to leave just that part out. The folder then shows
  **–** (partly ticked).
- **Click a – box** to tick the whole folder again.
- **Files in this folder**: when a folder has games of its own *and* subfolders (for example
  *Nintendo → Super Famicom*), the first row inside it is *Files in this folder*. Tick it to keep
  those games without ticking every subfolder. For example: tick *Files in this folder*, *SA-1* and
  *Satellaview*, and leave *MSU-1* unticked.
- Ticking every part of a folder one by one turns it into a full tick automatically.

The strip at the top shows how big your selection is, how much is already synced and how much is
left to download. Your ticks are saved instantly - restarting doesn't lose them. **Clear selection**
unticks everything (downloaded files stay where they are - see section 6 to remove them).

## 4. Sync

Click **Sync selected**. Rom Sync:

1. re-reads the ticked folders on the website (to catch changes),
2. works out which files are **new**, **unfinished** or **changed**,
3. downloads only those. Files you already have and that haven't changed are skipped without
   contacting the site.

Run it again any time - it only ever fetches what's missing or changed. If you copied files into
the download folder yourself, Rom Sync recognises them (by size) and doesn't download them again.

**Choosing where folders go (Saved as).** Next to each folder's name the tree has a **Saved as**
column with the folder's full path in your download folder: *Apple* shows `/Apple`, its subfolder
*II* shows `/Apple/II`. To put a folder somewhere else, click the path, type the one you want and press
**Enter**:

| You type for *Apple/II* | It goes to |
|---|---|
| `/Apple/2` | renamed, still inside *Apple* |
| `/Apple II` | its own folder at the top of the download folder |
| `/Computers/Apple/II` | that folder, created if needed |
| *(empty)* | back to `/Apple/II` |

Everything inside the folder goes along with it. A folder you keep inside its parent's folder (like
`/Apple/2`) moves along if you later move *Apple*. Changed folders show in colour, moved ones in
italics.

**Using RomM's platform folders.** RomM finds games by platform folder names such as `sega32`,
`snes` or `acorn-archimedes`. You don't need to know them: clear a folder's Saved as field and start
typing the platform, for example *32x* or *super nintendo*, and pick it from the list. The field gets
RomM's folder name (`/sega32`); press Enter to save. To keep a folder *inside* a platform, add to it:
`/sega32/Extras`. A small badge next to the field shows which RomM platform a folder is saved under.

**Quicker syncs.** Before a sync, Rom Sync reads the site's list of recently changed files and
re-reads only the ticked folders that have something new; if nothing changed, it goes straight to
checking your files. Every ticked folder is still re-read in full at least once a day, and whenever
the list doesn't reach back to your last sync. The log says which it did. To always re-read
everything, untick "… only the ones the site's list of recent changes names" in Settings.

**When the site renames a folder** (in October 2026 it dropped the date from every folder name),
Rom Sync notices at the next scan or sync: your ticks and Saved as move to the new name, and files
it already downloaded are moved into the new folder instead of being downloaded again. Run a sync
before using Clean up after such a change, so files still in an old folder are moved first.

**When the site gives a folder a different name** (in November 2026, for example,
*Nintendo/Super Famicom* became *Nintendo/Super Nintendo Entertainment System*, *Audio [FLAC]*
became *FLAC* and *fixdats* moved into *DATs*), Rom Sync can't tell it apart from a folder that was
removed. After a scan the log names every ticked folder that isn't on the site any more. For each
one, tick the new folder and give it the same **Saved as** place as the old one: its files are then
recognised and nothing is downloaded again. Until you do, Clean up lists those files under
**No longer on the site** - untick them there instead of deleting them.

Many folders on lolroms carried the date of their set, like *Archimedes (20231029-220453)*. Hover over
the row and click **−date** to save it as just *Archimedes*. When the site later moves the folder to a
newer date, your ticks and where you save it go along with it, and only new or changed files are
downloaded.

Files you already downloaded aren't moved when you change where a folder goes: move them yourself
before the next sync (Rom Sync recognises them by size), or let the sync download them again and remove
the old copies with Clean up. Saved as can't be changed while a scan or sync runs, and is hidden on a
phone (not enough room).

Every downloaded file gets the **date shown on the website**, so you can sort by date in your file
manager to see what's new; folders get the date of their newest file. Files get permissions **777**
(everyone can read and change them) unless you change that in Settings.

**Stop** ends the current scan or sync; unfinished files continue next time.

## 5. Watching progress

On a phone, the Activity, Log and Downloading panels are under the folder tree - scroll down to see them.

The right-hand side shows:

- **Activity** - what's running. During a sync, the **This sync** box shows the total size of the
  sync, a progress bar, how many files are left, the time remaining and roughly when it will finish.
  Below it: counts of new, updated, resumed, up-to-date and failed files, the speed, and how many
  downloads run in parallel.
  **Click any of New, Updated, Resumed, Up to date or Failed** to see exactly which files they are
  (for failed files, also why).
- **Log** - everything that happens, newest at the bottom.
- **Downloading** - every file being downloaded right now, with its own progress bar, percentage,
  speed and time left.

**Activity log** (button at the top) shows everything that changed in your download folder, day by
day: how many files were added, updated, deleted (by Clean up) or failed, with their sizes. Open a
day to see the files. It goes back a year.

**If lolroms.com goes down** in the middle of a sync, Rom Sync notices (a file fails three times and
the site itself doesn't answer) and waits instead of marking everything as failed. The pill at the
top says *Waiting for site* and the Activity panel says since when, and when it checks next. When the
site is back, downloads carry on by themselves where they stopped. If it stays down longer than the
setting *When the site is down, wait up to* (12 hours by default), the sync pauses and the next sync
picks up from there. A single file that keeps failing while the site works is still reported as
failed after three tries.

Rom Sync finds by itself how many downloads the site allows at once, and slows down when the site
asks it to. If the site's **daily download limit** is reached, the sync pauses ("Paused: …") and
the rest is downloaded at the next sync.

## 6. Clean up files you no longer sync

Rom Sync never deletes anything by itself. After each sync it checks the download folder and, if
it finds files that aren't part of the sync any more, the Activity panel says so - for example
*"12 files (3.4 GB) in the download folder aren't part of the sync any more"* - with a **Review**
button. (Without a message, the button is called **Clean up…** and checks the folder right away.)

The Clean up window sorts those files into groups:

| Group | What it means | Ticked at first |
|---|---|---|
| **No longer on the site** | lolroms removed or renamed them | yes |
| **Unfinished downloads that aren't needed** | half-downloaded files of something you no longer sync | yes |
| **Not ticked any more** | still on the site, but you unticked their folder | no - leave these if you want to keep them |

Tick or untick whole groups or single files, then click **Delete selected…**. A red bar asks
*"Delete 12 files (3.4 GB) from the download folder for good?"* - only **Delete 12 files** removes
them; **Cancel** keeps everything. Folders left empty are removed too. If you tick a folder again
later, its files are downloaded again.

Rom Sync only lists files it can be sure about: folders it couldn't read (red in the tree), folders
it hasn't read yet, hidden files and folder links are never listed. Deleting isn't possible while a
scan or sync is running.

### Check the folder after changing files yourself

If you delete, move or copy games in the download folder yourself (in Unraid, a file manager, over
the network), Rom Sync doesn't notice until you tell it. Click **Check folder** at the top. Rom Sync
reads the download folder - it doesn't contact the website, and it downloads and deletes nothing -
and then:

- files you **deleted** stop counting as synced, and show in the **Activity log** as deleted. If
  their folder is ticked, the next **Sync selected** downloads them again (untick it if you don't
  want them back);
- files that are **cut short** or a different size stop counting as synced; the next sync finishes
  or replaces them;
- games you **copied in** count as synced, if their size matches the website's, so they aren't
  downloaded again;
- the Clean up summary is refreshed too.

The Activity panel then says what it found, for example *"1,204 of 1,210 catalog files are in the
download folder; 6 synced files are missing"*. If the download folder looks empty or can't be read
(for example the share isn't mounted), Rom Sync changes nothing and tells you to check the folder.

## 7. Settings

Open the menu (☰, top right) and choose **Settings**.

| Setting | What it does |
|---|---|
| Download folder | Where files go (fixed in Docker - set by the container's folder mapping) |
| File types | Archives (zip, 7z, rar…), everything the site lists, or only the extensions you name |
| Parallel downloads | *As many as the server allows* (recommended; upper limit 4 by default, as the site's own downloader takes one file at a time) or a fixed number |
| Speed limit | e.g. `10M` for 10 MB/s; empty = unlimited |
| Keep free on disk | Downloads pause before free space drops below this (default 2G) |
| When the site is down, wait up to … hours | How long a sync waits for lolroms.com to come back before pausing (default 12; 0 = don't wait) |
| File permissions | For downloaded files and new folders; default 777; empty = system default |
| Sync automatically every … hours | 0 = off |
| Full site scan every … days | Picks up new folders (used with the automatic sync) |
| Re-read the ticked folders before each sync | Recommended; catches files the site changed |
| Continue an unfinished sync when the app starts again | After a restart, crash or reboot |
| Ask the server about every file I already have | Exact but slow (one request per file); rarely needed |

## 8. Keep it up to date automatically

Set **Sync automatically every** to, say, `6` hours and **Full site scan every** to `7` days. The
Activity panel shows when the next automatic sync will run. New files on the site arrive by
themselves; new folders arrive too if their parent folder is ticked.

## 9. Restart, shut down and update

- **Menu** (☰, top right): **Restart** brings Rom Sync back in a few seconds; **Shut down**
  stops it until you start it again (Unraid: Docker tab → rom-sync → Start, or Compose Up; Windows:
  `start.bat`). A sync that was running continues when it starts again.
- **Updating on Unraid**: Docker tab → Compose → rom-sync → **Compose Up**. It downloads the newest
  version from GitHub and rebuilds; your catalog, ticks and files stay. Check the version next to
  the title afterwards.
- **Theme**: the menu's **Light theme** / **Dark theme** switches between them.

## 10. RomM

Showing your games in RomM is done by [ROM Mapper](https://github.com/sireteanu/rom-mapper), a
separate app (Rom Sync's RomM Mapper moved there in version 1.3.5). It reads Rom Sync's download
folder from disk, so the two work side by side. To keep the choices you made in Rom Sync's RomM
Mapper, copy `romm-mapper.json` from Rom Sync's config folder into ROM Mapper's config folder.
The platform links Rom Sync made stay in place.

## 11. Troubleshooting

**The page doesn't open / Rom Sync won't start.** On Windows run `start.bat` (the window stays open
on errors) and look at `config\rom-sync.log`. If it says the port is in use, another program uses
8484: start with `start.bat --port 8485`. On Unraid, check the container's log in the Docker tab.

**Files show today's date instead of the website's.** Run a sync: files already there are re-dated.
If the log says "Could not set file dates", Rom Sync isn't allowed to change those files - usually
because they were copied in as another user. On Unraid run *Tools → New Permissions* on the share
(or `chown -R nobody:users <folder>`), then sync again. When copying with FileZilla, turn on
*Transfer → Preserve timestamps*.

**A folder's own files don't download.** Open the folder and tick **Files in this folder** (only
ticking its subfolders leaves its own files out).

**"Paused: …" during a sync.** The site's daily limit was reached; the next sync continues.

**The page is empty or says "Lost contact with Rom Sync" right after an update** (versions before
1.3.9): your browser is still using the old version's script. Press **Ctrl+F5** once.

**The folder list is empty after an update.** Rom Sync started with a new catalog, so it can't see
the old one. The log's first lines say which catalog it uses and warn if the download folder
already has files. Check that the container's `/config` mapping points at the folder with your
old `catalog.db` (your ticks are stored there), then Compose Up again.

**The log says "lolroms is refusing Rom Sync".** lolroms only lets automated downloads through
when they identify themselves like its own bulk downloader (`bulk_download.py` on the site), and
Rom Sync does that. When the site refuses it anyway, Rom Sync first reads the site's current
`bulk_download.py` and tries again with what it finds there; this message means that didn't work
either. Nothing in your catalog or download folder was changed. Try again later, and look for a
newer Rom Sync on GitHub if it keeps happening.

**Rom Sync can't reach the site, but it loads in your browser.** Rom Sync waits (Settings → "scans
wait up to") and carries on by itself once it gets through. If it never does while the site works
in your browser, the problem is between your server and the site, not the site itself. Open a
terminal on the server and run the check in README.md ("Rom Sync can't reach the site"), and send
the result along with the log.

**Something else?** The log (right side, and `rom-sync.log` in the config folder) says what went
wrong. Open an issue on GitHub with the relevant log lines.
