# Learning guide: the laptop work, step by step

This guide explains what we did, the commands behind it, and how to check your own work. Read it in order, or jump to a section. Paths use `~` for your home folder, and `$USER` for your username.

Every command here either reads something or changes something you own. Commands that need `sudo` are marked, so you know to expect a password prompt.

---

## 1. Reading the laptop's temperatures and throttling

**The idea.** A laptop slows itself down (throttles) when a chip gets too hot. Throttling is the real problem to measure, more than the temperature alone. A healthy laptop idles at a moderate temperature and throttles very little.

**Useful readings.**

- **Temperatures:** `sensors` shows the CPU and fan sensors.
- **GPU:** `nvidia-smi` shows the NVIDIA card's temperature, power, memory, and which programs use it.
- **Throttle counter:** the CPU keeps a running total of throttle events since boot. The file is:
  ```
  cat /sys/devices/system/cpu/cpu0/thermal_throttle/package_throttle_count
  ```
  A single reading means little. Read it twice, a set time apart, and subtract. The one-liner we used does that for one minute:
  ```
  bash -c 'a=$(cat /sys/devices/system/cpu/cpu0/thermal_throttle/package_throttle_count); sleep 60; b=$(cat /sys/devices/system/cpu/cpu0/thermal_throttle/package_throttle_count); echo "throttle events in 60 s: $((b-a))"'
  ```
  The `bash -c` wrapper matters: the `$(...)` syntax behaves differently in fish, which is the default shell here.

**What the numbers meant on this laptop.**

| Condition | Result |
|---|---|
| Idle, before BIOS changes | about 50 throttle events per second, CPU about 82 °C |
| Idle, after BIOS changes | under 1 per second, CPU about 76 °C |
| Right after DOOM Eternal | 213 in one minute |

The BIOS changes removed most of the constant throttling, but the temperatures were still high, so the cooling itself needs a repair.

**Why the BIOS changes helped.** Lenovo's Lenovo Configuration screens set how much power the chip may draw. The defaults are gentler. These changes went back to them:

- Performance Mode Extreme → Default recommended
- Smart Mode Enabled → Disabled recommended
- System Peak Power Limit Unlock → Normal recommended

**Lesson.** A single temperature reading is weak evidence. Compare throttling and temperature under the same load, and under idle, and write the numbers down with the time and mode.

---

## 2. Gaming: MangoHud and Sober

### MangoHud (an on-screen stats overlay)

**Install** (needs sudo):
```
sudo pacman -S mangohud lib32-mangohud
```
`lib32-mangohud` is needed for 32-bit games, which Steam uses for many launchers.

**Turn it on** in Steam: right-click the game → Properties → Launch Options, then enter:
```
mangohud %command%
```

**Keys** (defaults, so they work the same whether game mode is on or off):
- **Right Shift + F12**: show or hide the overlay
- **Left Shift + F1**: cycle the frame-rate limit

The frame-rate key only does something once a limit is set in MangoHud's config. The config is `~/.config/MangoHud/MangoHud.conf`, and the setting is `fps_limit=`, a comma-separated list of values.

**Testing.** Play a demanding section for 20 to 30 minutes, note the peak CPU and GPU temperatures, and then run the throttle one-liner from section 1. Record the mode, whether the frame cap was on, and the time.

### Sober (the Roblox client)

Sober is only distributed as a Flatpak. Flatpak is a sandboxed app format, and the Flathub store is where Sober is published.

**Install** (needs sudo once for Flatpak itself):
```
sudo pacman -S flatpak
flatpak remote-add --if-not-exists flathub https://flathub.org/repo/flathub.flatpakrepo
flatpak install flathub org.vinegarhq.Sober
```

The message "directories are not in the search path" after `remote-add` is only a note. The app menu entry shows up after you log out and back in, and until then you can run `flatpak run org.vinegarhq.Sober`.

**Checking which GPU a program uses.** A program that uses the NVIDIA card loads NVIDIA's driver libraries. You can see the libraries in the process's memory map:
```
grep -c nvidia /proc/PID/maps
```
A number above zero means the NVIDIA card is in use, and zero means the Intel graphics. The Sober wrapper's child process is usually the game, so check the children as well:
```
pgrep -P PID
```

**Lesson.** When a program is slow, find out which GPU it's really using before changing settings. Here, Sober was on the Intel graphics, and the menu lag may come from that. We didn't change it yet, and the fix (a Flatpak override that sets NVIDIA offload variables) is documented in the conversation, not applied.

---

## 3. Bluetooth earbuds and Discord

When earbuds drop out during a call, the usual cause is the Bluetooth profile switching to a two-way "headset" mode when the microphone opens. Listening mode (`a2dp-sink`) has high-quality audio but no microphone.

**Checks, in the order we used them:**

1. **Which profile is active.** Run this while in a call:
   ```
   pactl list cards | grep -E "bluez_card|Active Profile"
   ```
   `a2dp-sink` means listening only. `headset-head-unit` means the microphone is active.
2. **Whether the buds' microphone is recording.** Run:
   ```
   pactl list short sources | grep -i bluez
   ```
   `bluez_input` is the buds' microphone. `IDLE` means nothing is recording from it right now. `RUNNING` means it is.
3. **Bluetooth log, during the drop.** Start this before the call, and watch it while the audio cuts out:
   ```
   journalctl -b -u bluetooth -f
   ```

**What we found.** The profile stayed on `a2dp-sink` and the buds' microphone stayed idle, so Discord was not using the buds' microphone at all. The next thing to check is Discord's input setting, then the log at the moment of the drop.

**Lesson.** Check what's actually happening (profile, source state) before guessing at a fix. A status that doesn't change while you speak tells you the microphone isn't in use.

---

## 4. Packages: pacman, AUR, and a local repository

### How the package managers differ

- **pacman** installs packages from the official repositories and the CachyOS repositories.
- **AUR** holds community build recipes. **paru** builds them for you.
- **`paru -Syu`** updates the official, CachyOS, and AUR packages in one go. It can't see anything that isn't in one of those places.
- **`paru -Qua`** lists the AUR packages that are out of date, without installing anything.
- **`-git` packages** are only checked for new commits when you pass `--devel` to paru.

### Local packages: a repository you own

Packages you build yourself, from a PKGBUILD that isn't on the AUR, can still be updated by `paru -Syu`. You do this by making a small local pacman repository:

1. **Build** the package with `makepkg`. A PKGBUILD is the recipe that `makepkg` follows.
2. **Add it to a repository folder** with `repo-add`. It creates a database file, `nyarch-local.db.tar.zst`, that pacman reads.
3. **Link the database names.** pacman reads `nyarch-local.db` and `nyarch-local.files`, which must be symlinks to the `.tar.zst` files:
   ```
   ln -sf nyarch-local.db.tar.zst nyarch-local.db
   ln -sf nyarch-local.files.tar.zst nyarch-local.files
   ```
   The update script does this for you now.
4. **Tell pacman about it** by adding this block to `/etc/pacman.conf` (needs sudo), above the first `[section]` header:
   ```
   [nyarch-local]
   SigLevel = Optional TrustAll
   Server = file:///srv/nyarch-local
   ```

**Why the folder is in `/srv`, not your home folder.** pacman downloads repository databases as a separate user, `alpm`. Your home folder is closed to other users (`drwx------`), so `alpm` can't reach a repo inside it. You can check this:
```
sudo -u alpm ls /path/to/repo
```
If that says "Permission denied", the repo is in the wrong place. The fix is a folder every user can read, like `/srv`, owned by you:
```
sudo mkdir -p /srv/nyarch-local && sudo chown "$USER" /srv/nyarch-local
```

**A config typo.** A message like `config file ... could not be read` means `/etc/pacman.conf` points at a file that doesn't exist. Find the line with `grep -n <name> /etc/pacman.conf`, and check the path. We found a `mirrorlistgam` typo under `[extra]`.

**Lesson.** Read the exact message from a failing tool. "Could not open file" from pacman was a permission problem, not a missing file, and the `sudo -u` test is what showed it.

---

## 5. The update checker: `tools/check-updates.sh`

**What it does.**

- Compares each **local** package's installed version with the PKGBUILD in your repo.
- Lists **AUR** updates with `paru -Qua`.
- Checks **GitHub** packages in two ways: `version` packages compare the PKGBUILD version, and `git` packages compare the upstream commit with the last one they were built from.
- Runs the **Elden Ring Save Manager** updater's `--check`. That app is an AppImage downloaded from its releases, so it doesn't use a PKGBUILD.

**Run it.**
```
./tools/check-updates.sh          # report only, changes nothing
./tools/check-updates.sh --build  # rebuild out-of-date local packages, and run the save manager's updater
```
Installing is done by `paru -Syu` afterwards, so this script never runs sudo.

**Add a package yourself.** Edit the arrays at the top of the script.

- `LOCAL`: `"name|folder that holds the PKGBUILD"`
- `GITHUB`: `"name|folder|upstream URL|version or git"`

**Lesson.** A tool that checks and then acts is safer if the check is the default and the acting needs an explicit flag. That's the pattern here.

---

## 6. Computer Manager steps (`steps/<machine>/`)

Computer Manager runs a folder of numbered scripts, one per setup task. Each script has three header lines:

```
# title: What this step does
# section: Where it appears in the list
# default: on | off | manual
```

Each script defines two functions, using the helpers in `_lib.sh`:

- `check()`: returns success if the step is already done, and otherwise prints one line saying what's missing. It must not change anything.
- `apply()`: makes the change.

The MSI laptop's HyprKWin step is `steps/msi-gf75/205-hyprkwin.sh`. It's off by default, and its `apply()` clones or pulls the repo, then runs `./install.sh --off`.

**Lesson.** Separating "is it done?" from "do it" lets you run the check on any machine without risk.

---

## 7. HyprKWin: tiling, the glossary, and reloading

HyprKWin is a KWin script that brings Hyprland-style tiling to KDE Plasma 6.

**Install and turn on or off.**
```
git clone https://github.com/mrichman45/hyprkwin ~/hyprkwin-src   # first time only
cd ~/hyprkwin-src
git pull                       # every time, before installing
./install.sh                   # asks whether to turn Hyprland mode on; --off installs with it off
hyprkwin status                # shows whether mode is on
hyprkwin on | off
./uninstall.sh                 # removes it
```

**The keybinding glossary (Super+Shift+G).** The list comes from `glossaryRows` in `script/contents/ui/main.qml`. Each row is a group, a label, and a list of action IDs. HyprKWin looks up each action's key. A row with fixed keys (not HyprKWin actions) is `[group, label, [], [keys]]`, and it's shown as written. We used that for MangoHud.

**Layout.** `script/contents/ui/Glossary.qml` draws the keys. A `Row` keeps each binding's keys on one line. A `Flow` wraps them onto new lines when space is tight, which is why the first attempt didn't fix the stacking.

**Reloading.** KWin keeps the script's QML in memory. After an update, `hyprkwin off` then `hyprkwin on` may not refresh the glossary, and logging out and back in always does. You can check the log for errors:
```
journalctl --user -b --no-pager | grep -i hyprkwin | tail -20
```

**A real bug we fixed.** The log showed `KWin.callDBus ... is not a function`. In this KWin version the call is the global `callDBus(...)`, and that one-line change fixed the live key lookup.

**Lesson.** When a log line names a missing function, check the API your version actually provides, not what you expect it to be.

---

## 8. Git: branches, merges, and what to commit

**The pattern we used.**

1. Make a branch for each change: `git checkout -b my-change`.
2. Commit with a clear message that says what and why.
3. Push the branch: `git push -u origin my-change`.
4. To put it on `main`, merge the branch in. Use `git merge --ff-only` when `main` hasn't moved. If it has, a regular `git merge` makes a merge commit and keeps all the history.
5. Push `main`.

**What we avoided.** Force-pushes, which rewrite history other machines may depend on. When a file was no longer wanted, we removed it with a new commit instead.

**Check before you push.**
```
git status        # what changed
git log --oneline -3
git fetch origin  # see what's on GitHub
```

**Lesson.** Small commits with clear messages are easy to undo. A commit you can revert is safer than a history you have to rewrite.

---

## 9. Where to look when something breaks

| Symptom | First check |
|---|---|
| Laptop feels hot, slow | `sensors`, the throttle one-liner, `nvidia-smi` |
| Game lags in the menu | which GPU it's on (`grep -c nvidia /proc/PID/maps`), and CPU use in `top` |
| Earbuds drop in a call | `pactl list cards`, `pactl list short sources`, the Bluetooth log |
| `paru -Syu` can't read a repo | `sudo -u alpm ls` on the repo folder, and the path in `/etc/pacman.conf` |
| HyprKWin change not showing | `hyprkwin status`, the journal, then log out and back in |
| An update script fails | read its last error line, then the command that produced it |

---

## 10. Things we left open

- **Lenovo cooling repair.** Book it with the throttle and temperature readings. The BIOS changes are documented above.
- **Sober on the Intel graphics.** Moving it to the NVIDIA card is an option, but it runs the card hotter. Test it before deciding.
- **`er-save-manager`.** It's a source-available app with no PKGBUILD, and it updates itself from its releases.
- **Packages in `LOCAL` and `GITHUB`.** Add any new ones yourself using the formats in section 5.
