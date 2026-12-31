# bc250-emulators

Emulator packages built for the AMD BC-250 (Zen 2 CPU, Cyan Skillfish GPU) running CachyOS / Arch Linux,
published as a pacman repository.

This repository contains **packaging only**. It does not contain or distribute keys, firmware, BIOS files or
games: you need to dump those from your own hardware.

The kernel, Mesa and Proton packages for the BC-250 live in a separate repository,
[linux-cachyos-bc250](https://github.com/MastaG/linux-cachyos-bc250).

## Install

Add the repository to `/etc/pacman.conf`:

```ini
[bc250-emulators]
SigLevel = Optional TrustAll
Server = https://github.com/MastaG/bc250-emulators/releases/download/repo
```

Then:

```sh
sudo pacman -Syu
sudo pacman -S lichii                # Switch 2: Lichii
sudo pacman -S lichii-bc250          # Switch 2: the BC-250 Lichii fork (can be installed beside lichii)
sudo pacman -S kytyps5-native-git    # PS5: KytyPS5-Native
sudo pacman -S kytylink              # on another PC: play what runs in KytyPS5-Native from there
```

## Lichii (lichii)

Until 2026-11-12 this package was called `lichii-bc250`; that name is now the BC-250 fork below. An installed
old `lichii-bc250` is replaced by `lichii` on the next `pacman -Syu` (pacman asks), with the same binaries, so
Steam shortcuts keep working.

[Lichii](https://github.com/zortos293/lichii), a Switch 2 emulator based on Eden, compiled for the BC-250:

- `-march=znver2 -mtune=znver2`, without RDSEED (broken on this APU) and XSAVES
- upstream's PGO profile plus ThinLTO
- system Qt 6, SDL3, FFmpeg and Boost instead of the bundled copies
- ships `lichii`, `lichii-cli` and the room server `lichii-room` (upstream's `eden-cli`/`eden-room`, renamed so
  they do not clash with Eden)

CI checks for a new upstream release four times a day and rebuilds when there is one, so `pacman -Syu` keeps it
current. The package version is upstream's build number (`build-130` → `130-<pkgrel>`).

### lichii-steam-sync

Installed together with `lichii` and with `lichii-bc250`. Adds every game in `~/Games/Switch2` (`.nup`, `.nx`, `.xci`, `.nsp`) to
Steam as a non-Steam shortcut, with the name and artwork from Nintendo's store (or SteamGridDB with an API key).

```sh
lichii-steam-sync                      # add new games, update existing shortcuts
lichii-steam-sync --migrate            # take over Eglantine/Lichii AppImage shortcuts (artwork and play time stay)
lichii-steam-sync --env NAME=VALUE     # add a launch variable to every shortcut (remembered)
lichii-steam-sync --clear-env          # forget the remembered variables
lichii-steam-sync --prune              # remove shortcuts of games that are gone, without asking
lichii-steam-sync --dry-run            # show what would change
lichii-steam-sync --emulator lichii --migrate        # switch the shortcuts to lichii
lichii-steam-sync --emulator lichii-bc250 --migrate  # ... or to the BC-250 fork
```

The shortcuts start `lichii-bc250` when it is installed, else `lichii`; with both installed the script says so.
`--emulator` picks one (or the path of another Lichii build); `--migrate` also switches the shortcuts that
already exist, keeping their artwork, play time and Steam settings.

Steam is closed while the shortcut list is written and started again afterwards.

- **Collection:** every shortcut it makes goes into the Steam collection **"Switch 2"** (`--collection NAME` for
  another name, `--no-collection` to leave collections alone). Shortcuts of deleted games are taken out of it.
  How the collections are made (this script, `kytyps5-steam-sync` and every script built on them):
  - A Steam collection is two things: its definition (name, Steam games) in Steam Cloud, and the non-Steam
    shortcuts in it, which Steam keeps on this machine only (`localconfig.vdf`). Steam does not keep a
    definition that another program writes into its cloud file, so a **new** collection is made by Steam
    itself: the script queues its name and shortcuts in `~/.local/state/bc250-steam-collections.json`, and
    the user unit `bc250-steam-collections` waits for Steam and makes it through Steam's own collection code
    (`journalctl --user -u bc250-steam-collections`). Steam then uploads it like one made by hand, so it
    shows on every machine of the account.
  - For that the script creates `~/.local/share/Steam/.cef-enable-remote-debugging`: Steam then opens its
    debugging port on 127.0.0.1:8080 (this machine only, as Decky uses it). Delete the file to close it;
    collections that already exist keep working, new ones then wait in the queue.
  - Shortcuts of a collection that already exists go straight into `localconfig.vdf` while Steam is closed.
- **Sync from Steam:** the script adds a shortcut for itself, **"Sync Switch 2 games"**, so you can run it with its default
  settings from Big Picture / Gaming Mode. Started from Steam it continues in a systemd user unit of its own
  (`journalctl --user -u lichii-steam-sync` shows what it did), closes Steam while it writes and starts it again.
  When there is nothing new, Steam stays open. Run from Steam it also removes the shortcuts of games whose file is
  gone (`--prune`). The shortcut is added once, when the package is installed;
  if you removed it, `lichii-steam-sync --add-self` adds it again. It keeps itself off Steam's "Recent games".
- **Optional, at every login:** `systemctl --user enable lichii-syncer` makes sure the "Sync Switch 2 games" shortcut is there
  for the Steam account that logged in last, before Steam starts (Gaming Mode and desktop alike). It leaves
  Steam alone when Steam is already running.

Tips for the BC-250:

- Mesh shaders: this repository's Mesa offers them (DirectMesh), but not yet for the ones Lichii's games use
  (Ocarina of Time's among them: black screens, missing geometry). So mesh draws go through Lichii's own compute
  fallback: `lichii` shortcuts get `EDEN_NX2_FORCE_MESH_FALLBACK=1`, and `lichii-bc250` sets it itself (also on
  the command line). `lichii-steam-sync --native-mesh` leaves it out of `lichii` shortcuts (remembered;
  `--no-native-mesh` undoes it), `LICHII_BC250_NATIVE_MESH=1` does the same for `lichii-bc250`.
  (`EDEN_NX2_NO_MESH=1` is a different switch: it skips mesh draws, which loses geometry.)
- Lichii needs a lot of memory (Ocarina of Time: ~10 GB plus ~6 GB of GPU memory): use enough swap on a fast SSD,
  not on a USB stick.
- Gaming Mode: `lichii` and `lichii-bc250` have gamescope composite while they run (`GAMESCOPE_COMPOSITE_FORCE`,
  set back when the emulator exits). Otherwise gamescope shows the game's frames directly, and those must fit in
  the BC-250's 512 MB of VRAM: with a game running, opening a menu could fail there ("drm: flip error: Cannot
  allocate memory") and take gamescope down with the game. `LICHII_DIRECT_SCANOUT=1` (launch option) turns it off.

## Lichii BC-250 fork (lichii-bc250)

[lichii-bc250](https://github.com/lethevimlet/lichii-bc250) is a fork of Lichii tuned for the BC-250 itself (RADV
query and semaphore fixes, the task/mesh shader fallback Zelda: Ocarina of Time needs, less memory use on 16 GB of
shared RAM, frame pacing). It has no releases: the package is built from the newest commit of its `main` branch,
with the same flags as `lichii` (`-march=znver2`, no RDSEED/XSAVES, PGO with the fork's own profile, ThinLTO).
The version is the commit date, commit count and hash (`20261112.r30626.g83071fda4-<pkgrel>`).

- `lichii-bc250` (the Qt emulator), `lichii-bc250-cli` (upstream's `eden-cli`) and `lichii-bc250-room`; nothing
  clashes with `lichii`, so both can be installed. Both use the same Eden folders (`~/.config/eden`,
  `~/.local/share/eden`, `~/.cache/eden`).
- `lichii-bc250` and `lichii-bc250-cli` set the fork's BC-250 tuning variables first (texture cache caps, split GPU
  thread, frames ahead, shader workers: `/usr/lib/lichii-bc250/lichii-bc250-env`). A variable you set yourself
  wins. The fork's launcher also sets `EDEN_NX2_VSYNC_HZ=30 EDEN_NX2_SWAP_INTERVAL=2 EDEN_VI2_MAX_RESOLUTION_MODE=1`,
  which are for Ocarina of Time only; `lichii-steam-sync` adds them to that game's shortcut by itself.
- The fork's settings template is in `/usr/share/doc/lichii-bc250/game.ini` (`oot.ini` before the fork's v18):
  `lichii-bc250-cli -f -c /usr/share/doc/lichii-bc250/game.ini -g <game>` (copy it first to change it).
  `lichii-bc250` (Qt) does not read it; per-game settings go in `~/.config/eden/custom/<TitleID>.ini`.
- Mesh draws go through Lichii's compute fallback (`EDEN_NX2_FORCE_MESH_FALLBACK=1`, see "Tips for the
  BC-250"); `LICHII_BC250_NATIVE_MESH=1` tries DirectMesh's mesh shaders instead.
- Steam shortcuts: `lichii-steam-sync` (installed with it) uses `lichii-bc250` when it is installed.
- The system tuning in the fork's README (swappiness, compaction, swapfile, UMA, TTM limit) is not done by the
  package.

## KytyPS5-Native (kytyps5-native-git)

`kytyps5-native-git` packages [KytyPS5-Native](https://github.com/superkeka/KytyPS5-Native)
through our fork's [`bc250` branch](https://github.com/MastaG/KytyPS5-Native/tree/bc250):
the BC-250 beta fork [KytyPS5-Native-beta](https://github.com/dmorazasanchez/KytyPS5-Native-beta)
(frame generation, title profiles) with superkeka's `dev` merged in, UnicronNL's
I/O and CPU work, and our read-path changes for games that stream their assets:
- **`POSIX_FADV_RANDOM`** on the game's files by default (`KYTY_APR_FADVISE=normal` turns it off);
- **reads issued ahead in the APR queue** (`KYTY_APR_LOOKAHEAD=1-3`, off by default, on in the streaming title's defaults);
- **`.zar` games read per block on worker threads, kernel read-ahead off** (`KYTY_ZAR_READAHEAD=1` turns it on; on the BC-250's PCIe 2.0 x2 M.2 it took bandwidth from the game's own reads), and KYL4 archives with LZ4 blocks (Cralant's work) that decompress faster: `kyl4conv in.zar out.zar` converts one.

PS5 games, with their GPU work running natively on the BC-250's PS5 APU (gfx1013).
It is built from the newest commit of that branch and rebuilt whenever it moves
(from 2026-11-28; the beta fork's `main` from 2026-11-18, on 2026-11-17
superkeka's `main`, from 2026-11-12 to 2026-11-17 the beta fork's releases). The version is the commit date, commit count and hash
(`20261117.r2448.gf820b8e-<pkgrel>`). Only use game files you obtained legally.

```bash
sudo pacman -S kytyps5-native-git
kytyps5-native        # the launcher; also in the application menu as KytyPS5-Native
```

**Installing it changes nothing on your system.** The kernel parameters, the
helper service and the group below are yours to set. Without them the emulator
still starts, but large games stall while loading and games heavy on async
compute are unplayable.

Where everything is:

| Path | What |
|---|---|
| `/usr/lib/kytyps5-native/` | The program, read-only: `kyty_launcher`, `kyty_emulator`, `kytyps5-run.sh`, `kyty-lodhw`, `kyl4conv`, `assets/`, `VERSION` |
| `/usr/bin/kyl4conv` | Converts a zstd `.zar` into KYL4 (LZ4 blocks, about 12% bigger, faster to read): `kyl4conv in.zar out.zar [hc_level] [threads]` |
| `/usr/bin/kytyps5-native` | Starts the launcher (also in the application menu) |
| `/usr/bin/kytyps5-run` | Starts a game from a Steam shortcut (step 3) |
| `/usr/bin/kytyps5-steam-sync` | Adds the games in `~/Games/PS5` to Steam as shortcuts, with their own name and artwork (step 3) |
| `/usr/share/kytyps5-native/patches/` | Preinstalled PS Patch System files: [ZiZc3's VI-Patch](https://github.com/ZiZc3/VI-Patch) v1.9.5 (game versions 01.002.001 and 01.002.002) with a port to 01.003.001, for the title's three regions. [deFIATer's merged patch pack](https://github.com/deFIATer/ps-patch-miami-complete-edition) is in `/usr/share/doc/kytyps5-native-git/ps-patch-miami-complete-edition/` for whoever prefers it (credits in `/usr/share/doc/kytyps5-native-git/ps-patches.md`); copy it to `~/.config/KytyPS5-Native/patches/` to use it. `kytyps5-run` copies a game's file to `~/.config/KytyPS5-Native/patches/<title id>.xml` on its first start with every patch off, except PPSA05754's offline start, without which it does not get past its first screen; switch them in the in-game menu. An unedited copy follows later versions, an edited one is kept |
| `/usr/lib/kytyps5-native/hlx/` | The HLX helper (`hlx_server.exe.so`, a Winelib program built with the package) that runs HLX FSR 4 under Proton 11.0 |
| `/usr/share/helixsr/` | The official [HelixSR](https://github.com/lonewolf0622/HelixSR) release, unmodified (package `helixsr`, a dependency). `kytyps5-run` unpacks its FSR 4 DLL into `~/.local/share/KytyPS5-Native/hlx` (with the helper's Wine prefix, made once) at the first start. Proton 11.0 comes from `proton-cachyos-native-bc250` (the BC-250 repository), or Steam's Proton 11.0. A game with a tested profile (`title-profiles`) then runs with HLX FSR 4 as its title defaults say; without these files it keeps its own upscaler |
| `~/.local/share/KytyPS5-Native/hlx/dlls/hlx-dlss/` | HLX DLSS (Model E), set up by itself at the first game start: a progress screen shows while HelixSR's own setup downloads NVIDIA's DLSS 310.7.0 DLL from NVIDIA's GitHub and builds the network (about 4 minutes on the BC-250, once), then the game starts. Without internet the screen says so, the game starts with FSR and the next start tries again. The built files stay on your PC. `KYTYPS5_HLX_DLSS_AUTO=0` in a game's env file skips it; `kytyps5-native --setup-helix-dlss` runs it by hand. Log: `~/.local/share/KytyPS5-Native/hlx/logs/helix-dlss-setup.log` |
| `/usr/bin/kyty-upscaler-scan` | Scans a game for the upscaler and frame generation and writes its profile to `~/.config/KytyPS5-Native/upscaler-profiles/` (`kyty-upscaler-scan ensure /path/to/game`) |
| `/usr/share/kytyps5-native-git/` | The fork's per-game defaults and tested profiles (`title-defaults`, `title-profiles`, `astro-templates`) |
| `/usr/bin/kyty_emulator` | The emulator on the command line (`kyty_emulator --help`, `kyty_emulator --game /path/to/game`) |
| `/usr/lib/systemd/system/kyty-lodhw.service` | The GPU helper (step 2), runs `/usr/lib/kytyps5-native/kyty-lodhw` as root, socket `/run/kyty-lodhw.sock` |
| `/usr/share/doc/kytyps5-native-git/` | Upstream's README and its kernel notes (`bc250-amdgpu.md`) |
| `~/.local/share/KytyPS5-Native/package/` | Your copy of the program. KytyPS5-Native keeps its saves and caches next to the program, which cannot be written in `/usr/lib`, so `kytyps5-native` and `kytyps5-run` copy it here (about 30 MB) on first start and after each package update, and run it from here. Games started from the launcher keep their saves and caches here too |
| `~/.local/share/KytyPS5-Native/data/` | Saves and caches of games started from Steam shortcuts; logs in `../logs/<title id>.log` |
| `~/.config/Kyty/Kyty.ini` | Launcher settings (game folders, options) |
| `~/.config/KytyPS5-Native/` | Optional `boot.webm` / `exit.webm`, played before a game from Steam and after leaving it |

The system Qt is used instead of upstream's bundled copy, and there is no
self-updater: `pacman -Syu` updates it.

Tested on a BC-250 (2026-10-29, upstream release `KytyPS5-Native-2026-10-29-b9a29ef`):
installs cleanly, creates no group and enables nothing, the launcher and
`kyty_emulator` start, the helper serves its socket to members of `render` and
refuses everyone else. On 2026-10-30 ASTRO BOT played from a Steam shortcut in
Gaming Mode (VRAM 512 MB, steps 1-3), in HDR, with a USB DualSense's motion,
haptics, adaptive triggers and speaker.

What you need besides the package:

- **Your own game dumps, decrypted.** Kyty runs a game from a folder that
  contains `eboot.bin` (with `sce_sys/param.json` for its title and id), or from
  a ZArchive (`.zar`) of such a folder, which it reads without unpacking. No
  games, firmware or system software come with it.
- **No PS5 firmware, BIOS or keys.** KytyPS5, which this fork builds on, implements
  the PS5's system libraries itself; the only modules it loads are the ones a game
  ships in its own `sce_module/` folder.
- **VRAM set to 512 MB** in the BIOS for the larger games (Gran Turismo 7, ASTRO
  BOT): the rest of the 16 GB is then RAM the game needs. On the modded P3.00
  "Chipset Menu" BIOS: Chipset > GFX Configuration > UMA Frame Buffer Size >
  512M. On the stock BIOS, without flashing:
  `sudo ./bc250memcfg UMA_SIZE 512` with
  [bc250_memcfg](https://github.com/fanoush/bc250_memcfg), then reboot.
  `cat /sys/class/drm/card*/device/mem_info_vram_total` shows 536870912 after it.
- **Memory:** 14 GiB of GTT for the larger games (step 1). Gran Turismo 7 uses
  about 12.6 of the board's 14.8 GB, so close other programs; a Steam shortcut
  (step 3) unloads Steam itself while the game runs.
- **Disk space** for the dumps, plus shader and pipeline caches that grow per game.
- **A game folder without btrfs compression.** CachyOS mounts btrfs with
  `compress=zstd`. A game then reads its assets through zstd in 128 KiB blocks:
  each small read fetches and unpacks a whole block. In a streaming open-world
  game the disk read about 1.5 times what the game got, and every read waited longer. Turn
  compression off for the folder **before** you copy a game into it (new
  files inherit it):
  ```bash
  mkdir -p ~/Games/PS5 && chattr +m ~/Games/PS5   # lsattr -d shows the m flag
  ```
  A game copied there earlier stays compressed until its files are rewritten
  (copy each file and move the copy over it). That takes more disk space:
  a large open-world game grew by about 150 GB.
- Vulkan through the Mesa (RADV) of [linux-cachyos-bc250](https://github.com/MastaG/linux-cachyos-bc250) for presentation and as fallback;
  the native path runs the game's own GPU commands.

#### Memory and swap on our test board

The package does not change any of this; it is how the board we test on is set
up, for comparison.

- **16 GB shared memory**: VRAM set to 512 MB in the BIOS (UMA), so about
  14.8 GB is RAM. `ttm.pages_limit=3670016` gives the GPU 14 GiB of GTT (step 1).
- **No zram** (`systemd.zram=0` on the kernel command line): a zram disk takes
  RAM itself, which is exactly what runs short when a game uses 12+ GB.
- **zswap** (`zswap.enabled=1 zswap.compressor=zstd zswap.max_pool_percent=25`,
  shrinker on): pages that have to leave RAM are first compressed in RAM, up to
  25% of it; the shrinker writes what stays cold on to the swap file.
- **A 32 GB swap file** on the NVMe (`/var/swap/swapfile`), behind zswap.
- **sysctl**:
  - `vm.swappiness=100`: rather move cold pages to zswap than drop the page cache.
  - `vm.page-cluster=0`: swap reads back one page at a time instead of eight.
  - `vm.compaction_proactiveness=100`: keeps large contiguous blocks free for GPU allocations.
  - `vm.vfs_cache_pressure=50` and `vm.dirty_ratio=10`.
  - `vm.max_map_count=1048576`: emulators make tens of thousands of memory mappings.
- **Steam closes while a PS5 game runs.** `kytyps5-run` (the Steam shortcut,
  step 3) stops `steam-launcher.service` before the game starts. Steam takes a
  good part of the RAM, and Gran Turismo 7 already uses about 12.6 of the
  14.8 GB. Steam starts again after every exit of the game, including a crash
  or a kill. `--keep-steam` in the launch options keeps it running.

### 1. Kernel parameters

| Parameter | Needed? | What it does |
|---|---|---|
| `ttm.pages_limit=3670016` | Yes | 14 GiB GTT. Without it games over 8 GiB of guest memory (Gran Turismo 7, ASTRO BOT, My First Gran Turismo) stall while loading |
| `amdgpu.sched_policy=2 amdgpu.vm_update_mode=0 amdgpu.cwsr_enable=0` | Recommended | Lets Kyty run the game's async compute on KFD queues. Without them games heavy on async compute (ASTRO BOT) are unplayable |
| `amdgpu.bc250_gfx_eop_events=2` | Recommended | Lets the native GPU backend take a game's end-of-pipe completion points straight from its interrupts, as the PS5 kernel does. Without it Kyty polls for them itself, which costs CPU time and delays them. Needs a kernel from linux-cachyos-bc250 (`0024-bc250-kfd-eop-events.patch`) |

`sched_policy=2`, `vm_update_mode=0` and `cwsr_enable=0` apply to **everything**
on the board, not only to Kyty. `sched_policy=2` helps some games and hurts
others (see
[Optional AMDGPU scheduler tuning](https://github.com/MastaG/linux-cachyos-bc250#optional-amdgpu-scheduler-tuning)), and the
[ROCm / KFD](https://github.com/MastaG/linux-cachyos-bc250/blob/main/docs/ROCM.md) guide recommends it for compute. If other
games get worse, take them out again while you are not playing PS5 games.
`bc250_gfx_eop_events` is off by default in the linux-cachyos-bc250 kernels because any
non-zero value sends every end-of-pipe interrupt of every game on the board
through that path. For PS5 games, set it to `2` and keep it there: removing it
can make the GPU page fault fixed in the 2026-12-06 kernels rarer, but only by
changing the timing, and the games run worse without it. Upstream's explanation of each option, and of its own patched
amdgpu (most of which the linux-cachyos-bc250 kernels now carry as patches `0008` and
`0023`-`0027`), is in `/usr/share/doc/kytyps5-native-git/bc250-amdgpu.md`.

Add them on CachyOS with Limine (each `sed` appends inside the quotes of the
existing `KERNEL_CMDLINE[default]+="…"` line, the only one `limine-mkinitcpio`
reads). If you already added `amdgpu.sched_policy=2` for scheduler tuning, use
`amdgpu.vm_update_mode=0 amdgpu.cwsr_enable=0` on the second line instead:

```bash
sudo sed -i 's|^\(KERNEL_CMDLINE\[default\]+=".*\)"$|\1 ttm.pages_limit=3670016"|' /etc/default/limine
sudo sed -i 's|^\(KERNEL_CMDLINE\[default\]+=".*\)"$|\1 amdgpu.sched_policy=2 amdgpu.vm_update_mode=0 amdgpu.cwsr_enable=0"|' /etc/default/limine
sudo sed -i 's|^\(KERNEL_CMDLINE\[default\]+=".*\)"$|\1 amdgpu.bc250_gfx_eop_events=2"|' /etc/default/limine
sudo limine-mkinitcpio
sudo reboot
```

Check after the reboot:

```bash
grep -o 'ttm.pages_limit=[0-9]*' /proc/cmdline                       # ttm.pages_limit=3670016
cat /sys/module/amdgpu/parameters/{sched_policy,vm_update_mode,cwsr_enable}   # 2, 0, 0
cat /sys/module/amdgpu/parameters/bc250_gfx_eop_events                # 2
```

Kyty also checks the GTT limit and `sched_policy` when a game starts from a
Steam shortcut, and names the ones that are off in its first notification.

To remove them again:

```bash
sudo sed -i -e 's| ttm.pages_limit=3670016||' \
    -e 's| amdgpu.sched_policy=2 amdgpu.vm_update_mode=0 amdgpu.cwsr_enable=0||' \
    -e 's| amdgpu.bc250_gfx_eop_events=2||' /etc/default/limine
sudo limine-mkinitcpio
```


**If you swap through zswap** (instead of zram), turn its shrinker off as well. With it on, zswap
writes cold pages to the swap device in the background, and the emulator's
threads then wait on the disk for them while a game streams its assets:

```bash
echo 'w /sys/module/zswap/parameters/shrinker_enabled - - - - N' | sudo tee /etc/tmpfiles.d/kytyps5-zswap.conf
sudo systemd-tmpfiles --create /etc/tmpfiles.d/kytyps5-zswap.conf   # now; the file applies it at every boot
```

The AppImage's `--install-helper` does the same.

### 2. The GPU helper and the `render` group

`kyty-lodhw` is a small helper that runs as root and does what the PS5's kernel
does for a game: the GPU's texture LOD statistics, and TLB flushes for the KFD
queues. Kyty talks to it over `/run/kyty-lodhw.sock`. The package ships the
service but does not enable it. The socket belongs to the group `render`, which
every Arch system already has; only its members can use it. Being in `render` then
means real access: through the helper, every member can read GPU registers and
write the few it allows. On a single-user board that is you; keep it in mind if
other accounts are in `render`.

```bash
sudo usermod -aG render "$USER"
sudo systemctl enable --now kyty-lodhw.service
```

Log out and back in (or reboot) so the new group applies to your session, then
check:

```bash
id -nG | tr ' ' '\n' | grep -x render     # render
systemctl status kyty-lodhw.service       # active (running)
ls -l /run/kyty-lodhw.sock                # srw-rw---- root render
```

To undo: `sudo systemctl disable --now kyty-lodhw.service` and
`sudo gpasswd -d "$USER" render`. Removing the package also disables the service.

### 3. Playing

- **Launcher:** `kytyps5-native`, then add the game's folder. A game started there gets the same per-game defaults,
  patch file and HLX setup as from a Steam shortcut (it starts through `kytyps5-run`), with the launcher's own
  settings. Builds before 2026-12-05 started the emulator directly, without them.
- **Steam (Gaming Mode):** let `kytyps5-steam-sync` add your games (below), or
  add `/usr/bin/kytyps5-run` as a non-Steam game by hand and give it the game
  folder as launch option: `"/path/to/game"`. Optional: `--keep-steam` after
  the folder keeps Steam running during the game (by default it is unloaded to
  free 2-3 GB of RAM for large games). It uses `xprop` (`xorg-xprop`, installed with the package).
- **Turn Steam Input off for that shortcut** (its controller settings in Steam).
  With Steam Input on, Kyty sees only Steam's virtual pad: no motion controls,
  haptics, adaptive triggers or controller speaker.
- **HDR** is off by default from a Steam shortcut since upstream's build of
  2026-11-04: ASTRO BOT looks washed out in HDR and upstream has not found why
  yet (their issue #7). The game then renders in SDR, which gamescope shows
  correctly inside Steam's HDR output. To try HDR anyway:
  `mkdir -p ~/.config/KytyPS5-Native && touch ~/.config/KytyPS5-Native/hdr`
  (with Steam's HDR on, Settings > Display); remove the file to go back. On the
  KDE desktop, turn HDR on in the launcher's settings for the game.
- **A USB DualSense** gets its own levels each time a game starts: speaker 50%,
  haptics 90%, the controller's mixer 100% (a new controller otherwise sits at
  40% and 80%, far quieter than on a PS5). Other levels for one shortcut:
  `KYTYPS5_DS_SPEAKER=70 KYTYPS5_DS_HAPTICS=100 %command% "/path/to/game"`;
  `KYTYPS5_DS_SPEAKER=off` leaves the levels alone. `amixer` (`alsa-utils`) sets
  the mixer. With `bc250-dual-audio`, version 0.17 or newer is needed for the
  haptics to reach the controller.
- **Add-ons (DLC) from a Steam shortcut:** `kytyps5-run` passes a game's
  add-ons to the emulator in two ways, and uses both when both are there:
  - **An `addcont` folder inside the game folder**, for example
    `~/Games/PS5/PPSA26344-app0/addcont/`, holding add-on packages that each
    have their own `sce_sys/param.json`. It is passed as `--addcont-dir`, the
    same as the launcher's add-ons folder setting. Nothing else is needed: the
    shortcut stays the same.
  - **For a game packed as a `.zar`**, which cannot hold that folder: keep the
    `addcont` folder in a folder of the archive's name without `.zar`, next to
    it (`~/Games/PS5/PPSA26344-app0/addcont/` beside
    `~/Games/PS5/PPSA26344-app0.zar`; that folder holds nothing else).
    `kytyps5-steam-sync` adds `--addcont-dir=<that addcont folder>` to the
    shortcut's launch options, and `kytyps5-run` passes it on as
    `--addcont-dir`. The option goes again at the next sync once the folder is
    gone.
  - **A licence list**, `~/.config/KytyPS5-Native/addcont/<title id>`: one
    add-on label per line (`<label>`, or `<label>=<folder with its data>`), a
    `#` starts a comment. Each line is passed as `--addcont`.
    `kytyps5-steam-sync` fills it in for games known to wait forever on their
    loading screen without their licences. For Ghost of Yōtei (PPSA26344) these
    are the 15 labels the KytyPS5-Native-beta fork's own launcher registers.

  The game's log (`~/.local/share/KytyPS5-Native/logs/<title id>.log`) shows
  the add-ons passed on each start (`add-ons: ...`).
- **The touch pad and cursor:** while a game runs, `kyty-lodhw` keeps the DualSense's touch pad from the desktop (the
  game still reads it), so it does not move a cursor; afterwards it is your mouse again. The mouse cursor is hidden
  during play (`KYTYPS5_HIDE_CURSOR=0` in the game's env file keeps it).
- **Upscaler, frame generation and other per-game variables:** the package is
  built with the fork's upscaler and FSR 3 frame generation (also in the
  in-game menu of the HOME button). The runner restarts itself through
  `systemd-run`, which drops Steam's launch options, so per-game variables go
  in `~/.config/KytyPS5-Native/env/<title id>`: one `NAME=value` per line, a
  `#` starts a comment. For example, after `kyty-upscaler-scan ensure
  ~/Games/PS5/PPSA26344-app0`:
  ```
  KYTY_UPSCALER_PROFILE=/home/deck/.config/KytyPS5-Native/upscaler-profiles/<profile>.json
  KYTY_UPSCALER=game
  KYTY_UPSCALE_PRESET=dynamic
  KYTY_FRAMEGEN=fsr3
  ```
  Frame generation works in HDR too once the fork has the HDR fix
  (dmorazasanchez/KytyPS5-Native-beta#1).
- **Decky plugin:** this package brings Kyty's own plugin. With
  [Decky Loader](https://decky.xyz) installed it is added when the package is
  installed or updated, and checked at every login (`kytyps5-native-decky`), so
  Decky Loader may also come later. The check never replaces a newer plugin or one
  you changed. Turn it off with `systemctl --user mask kytyps5-native-decky`.

#### Adding your games to Steam: `kytyps5-steam-sync`

Put each game in its own folder under `~/Games/PS5` (for example
`~/Games/PS5/PPSA21564-app0`, the folder with `eboot.bin` and `sce_sys/`), then
run from a terminal or over SSH:

```bash
kytyps5-steam-sync                  # adds every game in ~/Games/PS5 that has no shortcut yet
kytyps5-steam-sync /mnt/games/ps5   # another folder
kytyps5-steam-sync --list           # only show what it finds and what differs
kytyps5-steam-sync --dry-run        # show what it would do, change nothing
kytyps5-steam-sync --prune          # also remove shortcuts of games you deleted, without asking
```

The [KytyPS5-Native AppImage](https://github.com/MastaG/KytyPS5-Native/releases/latest) carries this script too:
`KytyPS5-Native-x86_64.AppImage --add-shortcuts ~/Games/PS5 [--prune]` runs it with the AppImage as the runner
(`--runner <AppImage> --update-runner --no-self --collection KytyPS5`). `--update-runner` points the folder's
existing shortcuts at that runner (so they follow the AppImage to a new path, or move from `kytyps5-run` to it);
`--no-self` leaves out the "Sync PS5 games" shortcut.

Each shortcut gets the game's own name from `sce_sys/param.json` with ` (PS5)`
behind it, and the game's own pictures as Steam artwork: `pic0` as the library
banner and background, `icon0` as the icon and the cover (PS5 `.dds` pictures
are converted to PNG). Running it again changes nothing for games that already
have a shortcut, apart from updating their artwork if the game's pictures
changed. When a game's folder is gone, it asks whether to remove that shortcut
and its artwork; `--prune` removes them all without asking. Run from its Steam
shortcut ("Sync PS5 games") it always does that.

A ZArchive of a game folder in `~/Games/PS5` counts as a game too: Kyty plays a
`.zar` without unpacking it, and its name and pictures are read out of the
archive. Make one with `zarchive` (`sudo pacman -S zarchive`):
`zarchive PPSA21564-app0 PPSA21564-app0.zar`. When a game folder is replaced by its
`.zar` (the same name plus `.zar`), or the other way round, the shortcut is kept and
only points at the other one, so play time and Steam settings stay. A dumped game is
stored unpacked, so the archive is often much smaller: Gran Turismo 7 went from
303 GB to 163 GB, ASTRO BOT from 149 GB to 49 GB. A game whose add-ons sit
in its folder's `addcont` keeps them in a folder of the same name beside the `.zar`
(see the add-ons item above). Pack the game without its `addcont` folder (move it out
first): inside the archive, `kytyps5-run` cannot pass it on.

Steam only reads its shortcut list when it starts, so when Steam is running the
tool asks to stop it, writes the list and starts Steam again (`--yes` skips the
question). It keeps a backup of the list next to it
(`~/.local/share/Steam/userdata/<id>/config/shortcuts.vdf.bak-<date>`). Game
folders linked in from another drive work too. Afterwards, **turn Steam Input
off** for each new shortcut (see above). `kytyps5-steam-sync --help` lists the
other options.

- **Collection:** every shortcut it makes goes into the Steam collection **"PlayStation 5"** (`--collection NAME` for
  another name, `--no-collection` to leave collections alone). Shortcuts of deleted games are taken out of it. How the
  collection is made: see the Switch 2 section above (the same code).
- **Sync from Steam:** the script adds a shortcut for itself, **"Sync PS5 games"**, so you can run it with its default
  settings from Big Picture / Gaming Mode. Started from Steam it continues in a systemd user unit of its own
  (`journalctl --user -u kytyps5-steam-sync` shows what it did), closes Steam while it writes and starts it again.
  When there is nothing new, Steam stays open. The shortcut is added once, when the package is installed;
  if you removed it, `kytyps5-steam-sync --add-self` adds it again. It keeps itself off Steam's "Recent games".
- **Optional, at every login:** `systemctl --user enable kytyps5-native-syncer` makes sure the "Sync PS5 games" shortcut is there
  for the Steam account that logged in last, before Steam starts (Gaming Mode and desktop alike). It leaves
  Steam alone when Steam is already running.

#### Performance and diagnostic switches (bc250 branch)

These go in the per-game env file (`~/.config/KytyPS5-Native/env/<title id>`, one `NAME=value` per line).

**Everyday switches:**

| Switch | Default | What it does |
|---|---|---|
| `KYTYPS5_LOG=0` | on | Drops Kyty's own log output, and with it the GEM lock statistics and the page-table journal, which cost time. The log keeps the start and exit lines. |
| `KYTY_FLIP_RATE=0\|1\|2` | the title's (1 in the streaming title's defaults) | Flips at every vblank, every second (30 fps at 60 Hz) or every third, whatever the title asks. `1` played smoother than uncapped in a streaming open-world title. The in-game menu's "Flip rate cap" switches between 1 and 0 while the game runs. |
| `KYTY_NATIVE_GPU_VA_DEFER=1` | title default | Mapping calls return at once; the page-table wait moves to the next GPU submission. |
| `KYTY_NATIVE_GPU_VA_BATCH=1` | off (on in the streaming title's defaults) | A batch of sparse-tile commits pays one TLB flush (needs kernel patch 0032). |
| `KYTY_NATIVE_GPU_STREAM_REHEAD=1`, `KYTY_NATIVE_GPU_STREAM_SLOT_RELEASE=1`, `KYTY_NATIVE_GPU_STREAM_LIVE_FLUSH=2` | off (on in the streaming title's defaults) | Keep a buffer's GPU work streaming as one job: a new chain after one ended early, IB slots freed as soon as the GPU is past them, and page-table updates made visible to the running job instead of ending it (LIVE_FLUSH needs kernel patch 0036). Fewer frames over 40 ms in the city (12% → 5%). |
| `KYTY_THREAD_RT=0` | on | Turns off running the title's threads real-time on 13 CPUs (Kyty's own threads on the rest). |
| `KYTY_NATIVE_GPU_KERNEL_PRT_REMAINDER=0\|1` | auto | Whether the kernel keeps partial-unmap remainders (0033), so Kyty can stop pre-splitting PRT mappings. Unset, Kyty reads `amdgpu.bc250_prt_remainder`; `1` assumes it, for tests; `0` always pre-splits. |
| `KYTY_AMM_UNBIND_BATCH=0` | on | Turns off batched unbinding of adjacent guest ranges. With it on and kernel 0035, a 54,211-range unmap during a loading screen takes ~120 ms instead of ~1.1 s. |
| `KYTY_ACM_ASYNC=1` | off | Runs the title's convolution reverb (libSceAcm) on its own thread (`kyty-acm`), as the PS5 runs it on its audio DSP. |
| `KYTY_ACM_TWO_LEVEL=0` | on | Goes back to convolving every filter block by block. By default, filters of 24 blocks or more run their tail in 4-block partitions: the same output, and about 60% less CPU for the reverb (20% → 8.5% of a core in a test scene). |

**Measurement:**

| Switch | What it records |
|---|---|
| `KYTY_NATIVE_GPU_FLIP_TRACE=1\|gpu` | `flips.csv` in the game's data folder: one line per flip. With `gpu` it also takes GPU clocks around every graphics buffer: time inside the title's buffers, their GPU waits, and the graphics ring's idle time split by what the next buffer was still waiting for (`idle_game/queue/translate/post/pump/flush/kernel_ms`). It writes `flipwaits.txt` too. Costs some CPU; for measuring only. |
| `KYTY_NATIVE_GPU_FLIP_STATS=1` | Per-flip statistics in the log: buffers per flip, held pieces, stream chunks. |

**Experiments, off by default.** None of these helped a streaming open-world title on our board; they
are kept for other games and for measuring:

| Switch | What it does | Result there |
|---|---|---|
| `KYTY_ACM_BYPASS=1` | Runs no convolution reverb; the reverb is silent. Diagnostic only. | −0.7 of the 11.5 busy cores in a dense scene; the frame-rate effect is not clear yet |
| `KYTY_NATIVE_GPU_FLUSH_FIRST=1` | Hands each translated chunk to the GPU before translating the compute buffers behind it | No change |
| `KYTY_NATIVE_GPU_FLUSH_EACH=1` | Hands each buffer to the GPU as soon as it is translated, instead of once per round | GPU waited less on Kyty, but the time moved into the game's own waits; no change in fps |
| `KYTY_NATIVE_GPU_PREP_THREAD=1` | A thread inlines and scans graphics buffers ahead of the translator | Worse, and one GPU hang |
| `KYTY_NATIVE_GPU_PRETOUCH=1` (`_KB=64`) | A thread pre-faults freshly mapped GPU memory views | 47% fewer page faults on game threads; no felt difference |
| `KYTY_NATIVE_GPU_KFD_PRIORITY=0-15` | Pipe priority of the title's compute queues (default 0, as on the PS5) | 15: no change |
| `amdgpu.bc250_fault_prefault` (kernel 0034, writable at runtime in `/sys/module/amdgpu/parameters/`) | Pages mapped per CPU fault on a GPU buffer (default 16) | 256 and 512 felt the same as 16. 512 crashes that title at startup about half the time, so keep 16 |

## KytyLink (kytylink)

[KytyLink](https://github.com/erewego/KytyLink) by erewego shows the PS5 game that runs on the BC-250 on another device in
your home network, and you play it from there: a PC, a Steam Deck, or a VR headset.

- **Install this package on the other PC**, one with Arch Linux or CachyOS. **Not on the BC-250**: its GPU decodes the pictures
  wrongly. The BC-250's side is already in `kytyps5-native-git`.
- **On the BC-250**, switch it on in Kyty's Decky plugin, or with `kytyps5-run --kytylink on`. It is off by default. A game that is
  already running has to be started again.
- If a firewall runs on the BC-250, open TCP port 47800 for your home network.
- Start `kytylink` on the other PC, pick the BC-250 and type the code that its screen shows.

Windows, the Steam Deck (AppImage), Steam Frame and Quest 3: take the file from
[KytyLink's releases](https://git.positron.app/Etisare/KytyLink/releases). Its README says what has been tried so far. On a Linux PC
that is not much yet, so please report what you find.

This package is built from the newest commit of KytyLink's main branch, for any x86-64 PC. CI checks four times a day.

## Building locally

```sh
./scripts/build-lichii-package.sh                # these resolve the newest upstream release/commit themselves
./scripts/build-lichii-bc250-package.sh
./scripts/build-kytyps5-native-git-package.sh
python3 -m unittest discover tests               # packaging tests
```

The packages land in `out/repo/`.

CI builds each package in its own job, side by side; a last job merges what they built into the release and
rewrites the database (`scripts/ci-build.sh --no-database` / `--database-only`).
