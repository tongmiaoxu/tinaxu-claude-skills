---
description: Make `sudo` commands run through Claude Code prompt interactively with Touch ID (or a password) via a native macOS dialog, instead of failing with "a terminal is required to read the password" or requiring you to switch to a separate terminal and re-type the command. Use when the user mentions Claude Code (or any AI coding tool) failing to run sudo, "sudo doesn't work in Claude Code", "sudo hangs" / "sudo fails" when an agent runs it, wanting Touch ID for sudo, or wanting to avoid switching terminals just to authenticate a privileged command.
---

# Interactive sudo approval for Claude Code (no terminal-switch)

Claude Code's Bash tool runs commands with no controlling terminal, by design (this enables
non-interactive/parallel execution — see upstream issues
[#9881](https://github.com/anthropics/claude-code/issues/9881),
[#18316](https://github.com/anthropics/claude-code/issues/18316),
[#30555](https://github.com/anthropics/claude-code/issues/30555)). That means plain `sudo`
can't prompt for a password the normal way. The fix here replaces `sudo` with a small wrapper
that authenticates through macOS's own native admin-authorization dialog (Touch ID, falling
back to password) — no separate terminal, no stored secret, and it works identically whether
the calling process has a terminal or not.

This skill is **macOS-only**. On Linux, use [`sudoplz`](https://github.com/crypdick/sudoplz)
instead (`SUDO_ASKPASS` + a GUI dialog + SSH-key-encrypted password) — don't try to adapt this
skill's mechanism there; `do shell script ... with administrator privileges` is an AppleScript/
macOS-only facility.

## 1. Confirm the problem

    tty          # "not a tty" confirms no controlling terminal is attached
    sudo -v      # fails immediately with "a terminal is required to read the password;
                 # either use the -S option ... or configure an askpass helper" — it fails
                 # fast, it does not hang

## 2. Do NOT reach for a Keychain-backed `SUDO_ASKPASS` helper

The obvious-looking fix is: store the sudo password once in the macOS Keychain, then have an
askpass script run `security find-generic-password ... -w` to read it back, assuming Keychain
will gate access with a Touch ID/password prompt. **This is wrong and was verified to be a
real security bug**, not just a rougher UX: `security add-generic-password` without an
explicit trusted-application ACL creates an item that **any process running as the user can
read silently, with zero prompt**. Tested live: a `sudo` call using such a stored password
succeeded with no dialog appearing at all. If you find such an item already set up (service
name suggesting "sudo" or "askpass"), delete it immediately:

    security delete-generic-password -a "$USER" -s <service-name>

Don't build on this approach — go straight to step 3.

## 3. Use macOS's native admin-authorization dialog instead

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

## 4. Build the wrapper

Generate `~/.claude/bin/sudo` from `templates/sudo-wrapper.sh.tmpl` in this skill (no
placeholders to substitute — the script is account-agnostic) and `chmod +x` it. The two-pass
escaping matters: once via `printf %q` per-argument for the inner shell, once more (backslash,
then double-quote) for the outer AppleScript string literal — skipping either pass breaks on
arguments containing spaces or quotes.

Add `~/.claude/bin` ahead of `/usr/bin` in the user's shell rc file (e.g. `~/.zshrc`):

    export PATH="$HOME/.claude/bin:$PATH"

**Known gotcha:** Claude Code snapshots its shell environment once per session. Editing the rc
file takes effect starting the *next* Claude Code session/terminal, not the one you're
currently running the edit from. Explicitly invoking the full path
(`~/.claude/bin/sudo <cmd>`) works immediately in the current session as a way to verify the
mechanism before a restart; verifying that plain `sudo <cmd>` resolves to the wrapper requires
a fresh session.

## 5. Test before declaring it done

From inside a live Claude Code session, run through the Bash tool and have the user confirm
they see a native prompt (a screenshot or the tool's stdout alone can't confirm this — ask):

    sudo whoami                          # expect: a dialog appears, approving returns "root"
    sudo touch "/tmp/a file with spaces" # expect: succeeds, correct filename created
    sudo ls /some-path-that-does-not-exist   # expect: nonzero exit, clear error text

Then start a fresh Claude Code session/terminal and confirm plain `sudo <cmd>` (no full path)
now resolves to the wrapper (`which -a sudo` should list `~/.claude/bin/sudo` first).
