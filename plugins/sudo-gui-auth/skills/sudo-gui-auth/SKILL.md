---
description: Make `sudo` commands run through Claude Code prompt interactively (Touch ID/password on macOS, a GUI askpass dialog on Linux), instead of failing with "a terminal is required to read the password" or requiring you to switch to a separate terminal and re-type the command. Use when the user mentions Claude Code (or any AI coding tool) failing to run sudo, "sudo doesn't work in Claude Code", "sudo hangs" / "sudo fails" when an agent runs it, wanting Touch ID for sudo, or wanting to avoid switching terminals just to authenticate a privileged command.
---

# Interactive sudo approval for Claude Code (no terminal-switch)

Claude Code's Bash tool runs commands with no controlling terminal, by design (this enables
non-interactive/parallel execution — see upstream issues
[#9881](https://github.com/anthropics/claude-code/issues/9881),
[#18316](https://github.com/anthropics/claude-code/issues/18316),
[#30555](https://github.com/anthropics/claude-code/issues/30555)). That means plain `sudo`
can't prompt for a password the normal way. The fix replaces `sudo` with a small wrapper that
authenticates through the OS's own GUI authorization dialog — no separate terminal, no stored
plaintext secret, and it works identically whether the calling process has a terminal or not.

The mechanism differs by OS — **detect it first** (`uname -s`: `Darwin` → macOS branch, `Linux`
→ Linux branch) and follow only that branch. Don't try to reuse the macOS mechanism on Linux:
`do shell script ... with administrator privileges` is an AppleScript/macOS-only facility, and
there's no equivalent.

## 1. Confirm the problem (both OSes)

    tty          # "not a tty" confirms no controlling terminal is attached
    sudo -v      # fails immediately with "a terminal is required to read the password;
                 # either use the -S option ... or configure an askpass helper" — it fails
                 # fast, it does not hang

## 2. macOS branch

### 2a. Do NOT reach for a Keychain-backed `SUDO_ASKPASS` helper

The obvious-looking fix is: store the sudo password once in the macOS Keychain, then have an
askpass script run `security find-generic-password ... -w` to read it back, assuming Keychain
will gate access with a Touch ID/password prompt. **This is wrong and was verified to be a
real security bug**, not just a rougher UX: `security add-generic-password` without an
explicit trusted-application ACL creates an item that **any process running as the user can
read silently, with zero prompt**. Tested live: a `sudo` call using such a stored password
succeeded with no dialog appearing at all. If you find such an item already set up (service
name suggesting "sudo" or "askpass"), delete it immediately:

    security delete-generic-password -a "$USER" -s <service-name>

Don't build on this approach — go straight to 2b.

### 2b. Use macOS's native admin-authorization dialog instead

    osascript -e 'do shell script "whoami" with administrator privileges'

This uses AuthorizationServices/SecurityAgent — the same system dialog macOS installers use —
with no persisted secret anywhere. Confirmed behavior, verified live through Claude Code's
Bash tool:

- A real native dialog appears and blocks until the user acts on it (Touch ID, or password if
  no biometric hardware — same dialog, no special-casing needed).
- Success returns the command's real stdout with exit code `0`.
- A failing inner command surfaces as an AppleScript `execution error` and the process exit
  code correctly matches the inner command's exit code (e.g. `ls /nonexistent-path` → exit `1`).
- Canceling the dialog surfaces as `execution error: User canceled. (-128)` with a nonzero
  exit — there is no silent false-success path either way.
- Repeated calls within a short window may not re-prompt. This is normal AuthorizationServices
  credential caching, the same category of behavior as `sudo`'s own timestamp cache in a real
  terminal — not a bug, and not something to "fix" by disabling caching.

### 2c. Build the wrapper

Generate `~/.claude/bin/sudo` from `templates/macos-sudo-wrapper.sh.tmpl` in this skill (no
placeholders to substitute — the script is account-agnostic) and `chmod +x` it. The two-pass
escaping matters: once via `printf %q` per-argument for the inner shell, once more (backslash,
then double-quote) for the outer AppleScript string literal — skipping either pass breaks on
arguments containing spaces or quotes.

Add `~/.claude/bin` ahead of `/usr/bin` in the user's shell rc file (e.g. `~/.zshrc`):

    export PATH="$HOME/.claude/bin:$PATH"

Then continue at step 4 (shared).

## 3. Linux branch

There is no AppleScript-style admin dialog on Linux, so don't try to reimplement one from
scratch. Instead configure [`sudoplz`](https://github.com/crypdick/sudoplz), an existing tool
built for exactly this: it wires a GUI askpass dialog (zenity/kdialog, whichever is present) up
to `SUDO_ASKPASS`, with the password itself SSH-key-encrypted on disk rather than stored in
plaintext.

### 3a. Install and configure

Fetch the current install/setup instructions from the sudoplz repo README rather than assuming
a fixed install command — treat that README as the source of truth for this step, since its
install method can change independently of this skill:

1. Install sudoplz per its README (binary release, `pip install`, or `cargo install`,
   whichever it currently documents).
2. Point `SUDO_ASKPASS` at it and make `sudo` use it by default. Depending on how sudoplz
   documents this, that's either exporting `SUDO_ASKPASS=<path-to-sudoplz>` and aliasing
   `sudo='sudo -A'` in the shell rc file, or a setup step sudoplz provides itself.
3. Before relying on it, confirm from the README (don't just assume) that the stored password
   is SSH-key-encrypted, not plaintext. If an install path instead stores a plaintext password
   or a secret with no access gating, stop and flag it instead of proceeding — that repeats the
   exact class of bug called out in 2a for macOS.

Then continue at step 4 (shared).

## 4. Known gotcha: shell rc changes need a fresh session (both OSes)

Claude Code snapshots its shell environment once per session. Editing the rc file (PATH,
`SUDO_ASKPASS`, alias) takes effect starting the *next* Claude Code session/terminal, not the
one you're currently running the edit from.

- macOS: invoking the full path (`~/.claude/bin/sudo <cmd>`) works immediately in the current
  session as a way to verify the mechanism before a restart; verifying that plain
  `sudo <cmd>` resolves to the wrapper requires a fresh session.
- Linux: verifying that plain `sudo <cmd>` (no `-A`, no full path) now triggers the askpass
  dialog also requires a fresh session.

## 5. Test before declaring it done (both OSes)

From inside a live Claude Code session, run through the Bash tool and have the user confirm
they see a native/GUI prompt (a screenshot or the tool's stdout alone can't confirm this — ask):

    sudo whoami                          # expect: a dialog appears, approving returns "root"
    sudo touch "/tmp/a file with spaces" # expect: succeeds, correct filename created
    sudo ls /some-path-that-does-not-exist   # expect: nonzero exit, clear error text

Then start a fresh Claude Code session/terminal and confirm plain `sudo <cmd>` (no full path,
no `-A` flag) now resolves to the wrapper:

- macOS: `which -a sudo` should list `~/.claude/bin/sudo` first.
- Linux: `sudo whoami` should trigger the askpass dialog with no extra flags needed.
