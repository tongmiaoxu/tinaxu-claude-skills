---
description: Diagnose and permanently fix a Windows-formatted (NTFS) external drive that mounts read-only on macOS, ending in an automated read-write remount that survives reboots and every plug/unplug cycle. Use when the user mentions an NTFS or Windows-formatted external drive being read-only on a Mac, "Mounty not working" / "Mounty won't remount", "can't write to NTFS drive on Mac", or wants a permanent (not one-off) fix for this.
---

# Making an NTFS drive permanently writable on macOS

macOS mounts NTFS volumes read-only by default. The durable fix is: macFUSE +
NTFS-3G provide a working read-write driver, then a small root-level
LaunchDaemon keeps the drive remounted read-write automatically on every
plug-in, without depending on a GUI helper app. This runbook was built from a
real debugging session and bakes in the non-obvious failure modes discovered
there — don't skip the "known gotchas" steps, they are the parts that
actually break.

## 1. Confirm the problem and install prerequisites

```bash
mount | grep -i ntfs          # confirms it's mounted read-only
diskutil list                 # find the drive's current disk identifier
```

If macFUSE + NTFS-3G aren't installed yet:

```bash
brew install --cask macfuse
brew tap gromgit/homebrew-fuse
brew install ntfs-3g-mac
```

After installing macFUSE, the user must approve its system extension in
**System Settings → Privacy & Security**. This sometimes takes a reboot (or
two) to fully stick — if a manual mount still fails afterward with a kext/
extension-related error, tell the user to reboot again before troubleshooting
further.

## 2. Identify the drive by its stable UUID, not its disk identifier

Disk identifiers (`disk4`, `disk6`, ...) change across reboots and re-plugs.
Always key any automation off the volume's UUID instead:

```bash
diskutil info /dev/diskNsN | grep -E "Volume Name|Disk / Partition UUID|Device Node"
```

## 3. Prove the manual mount works before automating anything

```bash
sudo <ntfs-3g path> /dev/diskNsN /Volumes/<MountName> -olocal -oallow_other -onoappledouble
```

Resolve the real `ntfs-3g` binary path first — Homebrew installs it as a
symlink, and you'll need the resolved path later for a Full Disk Access
grant (symlinks don't reliably resolve there):

```bash
readlink -f "$(command -v ntfs-3g)"
```

If this manual command fails, stop and debug it here before building any
automation on top of it — this is the same on Apple Silicon (`/opt/homebrew`)
and Intel (`/usr/local`) Macs, only the prefix differs.

## 4. If the user already has Mounty installed and it isn't working

Check whether Mounty is actually detecting the drive at all, or crashing
silently on it:

```bash
/usr/bin/log show --style compact --last 1h --predicate 'process == "Mounty"'
```

(Note: use the absolute path `/usr/bin/log` — some shells have a `log`
builtin/alias that shadows the real command and produces a confusing
"too many arguments" error instead of running it.)

A known failure signature: macOS's newer **FSKit**-based native NTFS driver
(visible as `fskit` in the `mount` output, introduced around macOS 15
Sequoia) formats its DiskArbitration mount info differently than the older
in-kernel NTFS driver Mounty was built against. Older Mounty releases can
throw an uncaught exception (e.g. `-[NSURL length]: unrecognized selector`)
the instant the disk appears, before ever reaching the logic that would
offer a remount — so Mounty looks alive in `ps aux` but never pops up or
acts, on every single plug-in. If you see a crash trace like this in the
log, this is a Mounty bug, not a config problem on the user's end — the fix
is to bypass Mounty with the LaunchDaemon below rather than debug Mounty
itself.

## 5. Build the permanent fix: a LaunchDaemon that auto-remounts on every plug-in

Generate these two files from the templates in this skill's `templates/`
directory, substituting:

- `{{VOLUME_UUID}}` — the UUID from step 2
- `{{MOUNTPOINT}}` — a fixed ASCII path, e.g. `/Volumes/<SomeName>` (don't
  reuse a volume name with non-ASCII characters as the mountpoint — pick a
  stable English name instead, and tell the user their drive will now always
  mount there instead of under its original volume-name path)
- `{{NTFS3G_PATH}}` — the **resolved**, non-symlink path from step 3
- `{{LABEL}}` — a reverse-DNS style identifier, e.g. `com.<name>.ntfs-auto-remount`

Then walk the user through installing them — this step needs `sudo`, which
requires an interactive password prompt that only works in the user's own
Terminal, not through an AI assistant's tool-calling. Give them the command
to run themselves:

```bash
sudo cp <script> /usr/local/bin/{{LABEL}}.sh && \
sudo chown root:wheel /usr/local/bin/{{LABEL}}.sh && \
sudo chmod 755 /usr/local/bin/{{LABEL}}.sh && \
sudo cp <plist> /Library/LaunchDaemons/{{LABEL}}.plist && \
sudo chown root:wheel /Library/LaunchDaemons/{{LABEL}}.plist && \
sudo chmod 644 /Library/LaunchDaemons/{{LABEL}}.plist && \
sudo launchctl bootstrap system /Library/LaunchDaemons/{{LABEL}}.plist && \
echo "INSTALLED AND LOADED OK"
```

### Known gotchas (both were real failures the first time this was built)

1. **macOS has no `flock`.** It's a Linux/util-linux tool, not shipped on
   macOS. A script that pipes through `flock -n 9 || exit 0` will silently
   exit immediately on every run with zero visible error unless you check
   stderr — the daemon looks like it's running fine but never does anything.
   The template here uses an atomic `mkdir`-based lock instead, which works
   with zero dependencies.

2. **A root LaunchDaemon still needs Full Disk Access.** Even running as
   root, opening a raw `/dev/diskNsN` block device from a background daemon
   (as opposed to an interactive `sudo` command run from Terminal, which
   typically already has Full Disk Access) fails with `Operation not
   permitted`. The fix is to add the **resolved** `ntfs-3g` binary path (not
   the Homebrew symlink) to **System Settings → Privacy & Security → Full
   Disk Access**, toggled on. Confirm this is done before testing — this is
   the step most likely to be skipped, and the resulting failure mode (clean
   unmount, then a silently-failed remount, leaving the drive completely
   unmounted) can look alarming if you don't already know to expect it.

## 6. Test before declaring it done

Force a run without waiting for a real unplug/replug:

```bash
diskutil mount diskNsN                                          # back to default read-only state
sudo launchctl kickstart -k system/{{LABEL}}
sleep 4
sudo tail -8 /var/log/{{LABEL}}.log
mount | grep -i -E "ntfs|macfuse"                                # note: a successful ntfs-3g
                                                                  # mount shows fstype "macfuse",
                                                                  # NOT "ntfs" - don't grep only "ntfs"
```

Then confirm the real-world trigger works: have the user physically unplug
and replug the drive, wait a few seconds, and re-check the log and mount
state the same way. `RunAtLoad` plus `WatchPaths` on `/Volumes` means it
should fire automatically within a second or two of the drive reappearing,
with no manual command run at all.
