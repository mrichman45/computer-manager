# Nyarch's look on KDE Plasma

Separate pieces; use any of them. Neither is part of Computer Manager.

## Nyarch Customize for KDE (`customize/`)

A KDE version of Nyarch Linux's Customize app (theirs is for GNOME), with four pages:

| Page | What it does |
|---|---|
| Layouts | Five Nyarch-style panel layouts: bottom panel; top panel with menu; top panel with menu and dock; top panel with dock; top panel with left dock. Your current panels are backed up before every change, and **Restore** puts any backup back. |
| Effects | Blur, wobbly windows, magic lamp (turns off "squash", which does the same job) and desktop cube. Changes apply at once. |
| Colours | Turns wallpaper-based colours (KDE Material You Colors) on or off, picks one of Nyarch's 13 accent colours, or goes back to following the wallpaper. |
| Desktop | Desktop icons on or off. Plasma's panels restart for a moment; the layout is backed up first. |

Install (from this folder):

```bash
paru -S --needed kde-material-you-colors kdeplasma-addons   # colours, and the cube effect
cd alternatives/nyarch-kde/customize
makepkg -si
```

Then open **Nyarch Customize** from the app menu. It only changes things inside a Plasma session.
Layout backups are in `~/.local/share/nyarch-customize-kde/backups/`.

To remove it: `sudo pacman -R nyarch-customize-kde`. Your panels stay as they are; restore a backup
first if you want your old ones.

Tests: `python -m unittest discover -s tests` (in `customize/`).

## Nyarch boot menu for Limine (`limine/`)

Puts Nyarch's GRUB art (Acchan, by RavioliMavioli) and Nyarch's blues and pinks on the Limine boot
menu, safely with Secure Boot on. The art isn't stored here: the script downloads it from Nyarch
Linux's GitHub, pinned to one version and checked against its SHA-256, then crops it to your screen.

```bash
cd alternatives/nyarch-kde/limine
./nyarch-limine.sh preview   # shows exactly what would change; touches nothing
./nyarch-limine.sh apply     # asks before changing anything
./nyarch-limine.sh undo      # your previous look back
```

What `apply` does, in order, stopping at the first problem:

1. Downloads and checks the art, crops it to the built-in screen's size, and shows you the change.
2. Asks you to type `yes`.
3. Backs up `/boot/limine.conf` to `/var/lib/nyarch-limine-theme/`.
4. Copies the picture to `/boot` and adds a marked block of settings above the boot entries. The
   old wallpaper and colour lines stay in the file, commented out, so undo can restore them exactly.
5. Runs `limine-update`, then `limine-enroll-config` and `limine-update` again, so the config hash
   is re-enrolled and Limine is signed again (the same order as Computer Manager's Limine step).
6. Checks the settings survived and that `sbctl verify` reports no newly unsigned files. If either
   fails, it puts the old look back by itself and tells you.

Undo removes only the block and the picture; your boot entries are never replaced with an old copy.

**If the laptop ever won't boot after this:** turn Secure Boot off in the BIOS (F2 at the Legion
logo), boot, run `./nyarch-limine.sh undo`, then turn Secure Boot back on.

Tests: `python3 -m unittest test_limine_theme` (in `limine/`).

## Nyarch boot splash (`plymouth/`)

Nyarch's Plymouth splash (the screen after the boot menu): its logo cycles through faces while
the laptop starts, with a paw-print password box. It picks pictures to fit your screen. It needs
the `plymouth` hook in mkinitcpio and `splash` on the kernel line, which CachyOS already has; the
script checks both and changes neither.

```bash
cd alternatives/nyarch-kde/plymouth
makepkg -si                    # installs the theme; files pinned to one Nyarch commit by SHA-256
./nyarch-plymouth.sh preview   # shows your current splash and what would change; touches nothing
./nyarch-plymouth.sh apply     # asks first
./nyarch-plymouth.sh undo      # back to the splash you had
```

If the built-in screen's graphics driver isn't loaded early (CachyOS leaves it out on NVIDIA
laptops), `apply` adds it in `/etc/mkinitcpio.conf.d/20-nyarch-early-kms.conf`, otherwise the
splash only shows at shutdown; undo removes that file again. `apply` saves your current splash's
name, switches to Nyarch's, runs `limine-update` (new
initramfs, re-enrolled config, re-signed Limine, as for the boot menu), then checks every rebuilt
initramfs contains the splash and nothing became unsigned. If not, it switches back by itself.

Same recovery as the boot menu: if it won't boot, Secure Boot off (F2), boot,
`./nyarch-plymouth.sh undo`, Secure Boot on. To remove the theme package afterwards, undo first,
then `sudo pacman -R plymouth-theme-nyarch-logo`.

## Nyarch login splash for Plasma (`plasma-splash/`)

The splash Plasma shows after you log in, while the desktop loads. Nyarch has none (it's a GNOME
distro), so this one is ours in Nyarch's style: the Nyarch logo cycling faces (>w<, OwO, UwU) above
its scrolling loading bar, switching to ^w^ when the desktop is ready. It reads its pictures from
the boot splash package, so install that first (`../plymouth`, `makepkg -si`); nothing else is
downloaded.

```bash
cd alternatives/nyarch-kde/plasma-splash
makepkg -si
```

Then System Settings → Colours & Themes → Splash Screen → **Nyarch**, and press ▶ to try it.
Plasma also lists it under **Global Theme** (it borrows Breeze's defaults to fill the gaps), so
don't apply it there: that would reset your colours, icons and window style to Breeze's.
To go back, pick Breeze there; to remove it, `sudo pacman -R plasma-splash-nyarch`. It only
changes the login splash; boot files and Secure Boot aren't involved.

## Catgirl Downloader (`catgirl-downloader/`)

Nyarch's image browser, KDE version (Qt + Kirigami), built as a normal package instead of the
Flatpak upstream ships:

```bash
cd alternatives/nyarch-kde/catgirl-downloader
makepkg -si          # run again later to update it to the newest code
```

## Japanese and other CJK text

Nyarch installs Noto CJK so Japanese, Chinese and Korean text shows properly everywhere:

```bash
sudo pacman -S --needed noto-fonts-cjk
```

## Extras: greeting, terminal, icons (`extras/`)

`nyarch-extras.sh` adds the rest of Nyarch's desktop touches. Each part turns on and off on its
own, and `off` puts back exactly what was there. Run it as yourself, not with sudo.

```bash
cd alternatives/nyarch-kde/extras
./nyarch-extras.sh status
./nyarch-extras.sh wallpapers on  # Nyarch's five wallpapers in ~/Pictures/Nyarch
./nyarch-extras.sh launcher on    # Nyarch's mascot as the application launcher icon
./nyarch-extras.sh fastfetch on   # Nyarch's logo in your fastfetch (as text: Alacritty can't show pictures)
./nyarch-extras.sh terminal on    # Alacritty see-through (82%, blurred), colours follow the wallpaper
./nyarch-extras.sh icons on       # Tela circle icons recoloured to your accent on every colour change
./nyarch-extras.sh anime on       # NekoPlay's anime extras in KDE's Haruna player (close Haruna first)
```

- **fastfetch** swaps only the logo for Nyarch's colour text logo (pinned, checked by SHA-256): your
  own fastfetch settings and information stay, or fastfetch's full default list if you had none. It
  keeps a copy of your `~/.config/fastfetch` and only adds a fish greeting if nothing runs fastfetch yet.
- **terminal** turns on pywal in KDE Material You Colors and imports `~/.config/alacritty/nyarch.toml`
  from your `alacritty.toml`; settings you set yourself in `alacritty.toml` still win.
- **icons** downloads the Tela circle icon theme (pinned commit) and sets KDE Material You Colors'
  `on_change_hook`, so the icons are rebuilt in the new accent colour each time it changes, like
  Nyarch does on GNOME. It won't replace a hook you already use. Log: `~/.cache/nyarch-icons.log`.

- **anime** brings NekoPlay (Nyarch's GNOME-only anime player) to KDE's own mpv player, Haruna:
  NekoPlay's three Anime4K v4.0.1 upscaling presets (official release, pinned by SHA-256) as
  **Alt+1** (1080p anime), **Alt+2** (720p), **Alt+3** (480p) and **Alt+0** (off), and NekoPlay's
  opening skip as **Alt+Right** (+90 s). NekoPlay uses Ctrl+0–3, but Haruna already uses those for
  resetting zoom, contrast and brightness. They show in Haruna under Settings → Custom commands.

Tests: `python3 -m unittest test_nyarch_extras` (in `extras/`).

## Nyarch Tour (`nyarch-tour/`)

Nyarch's own KDE walkthrough of its features, pinned to a reviewed commit: `makepkg -si` in that
folder. Its "snapshots" button opens Timeshift, which this laptop doesn't use (snapper does).

Nyarch Assistant and its desktop pet (Acchan on the desktop) were tried and removed; they're in
this repository's git history if wanted again. Nyarch's other KDE apps are left out on purpose: **Nyarch Scripts** runs scripts downloaded live as
root (some wipe pacman's keyring), and **Nyarch Updater** runs `pacman -Syu --noconfirm`, skipping
your update reviews; CachyOS's updater covers it.

## Credits

Based on [Nyarch Linux](https://github.com/NyarchLinux/NyarchLinux) and its
[Customize app](https://github.com/NyarchLinux/NyarchCustomize) (GPL-3.0); the accent colours are
Nyarch's. The boot art is by RavioliMavioli and the splash adaptation by Cloveian, as credited by Nyarch Linux. Colours come from
[KDE Material You Colors](https://github.com/luisbocanegra/kde-material-you-colors); accent icons use
[Tela circle](https://github.com/vinceliuice/Tela-circle-icon-theme) by vinceliuice; terminal colours use
[pywal16](https://github.com/eylles/pywal16); upscaling uses
[Anime4K](https://github.com/bloc97/Anime4K) by bloc97 (MIT) in [Haruna](https://haruna.kde.org).
