# tinaxu-claude-skills

A personal marketplace of [Claude Code](https://claude.com/product/claude-code) plugins and skills — each one built from a real problem, then generalized into something reusable.

## Install

```
/plugin marketplace add tongmiaoxu/tinaxu-claude-skills
/plugin install mac-ntfs-writable@tinaxu-claude-skills
/plugin install sudo-gui-auth@tinaxu-claude-skills
/plugin install ai-short-film@tinaxu-claude-skills
```

## Plugins

| Plugin | What it does |
| --- | --- |
| [`mac-ntfs-writable`](./plugins/mac-ntfs-writable) | Diagnoses and permanently fixes a read-only NTFS/Windows-formatted external drive on macOS — automated read-write remount via `ntfs-3g` and a LaunchDaemon, no dependence on GUI helper apps like Mounty. |
| [`sudo-gui-auth`](./plugins/sudo-gui-auth) | Makes `sudo` commands run through Claude Code prompt interactively via a native GUI dialog — Touch ID/password on macOS, an askpass dialog on Linux — instead of failing or requiring a separate terminal. |
| [`ai-short-film`](./plugins/ai-short-film) | Turns a rough idea into a finished 30–60s AI short film: plans the shots and writes prompts for Gemini stills and Google Flow clips, then adds free offline narration, captions, transitions and music, and assembles the MP4 with ffmpeg. |

## Adding a new plugin

1. `mkdir -p plugins/<name>/.claude-plugin plugins/<name>/skills/<name>`
2. Add `plugins/<name>/.claude-plugin/plugin.json` and `plugins/<name>/skills/<name>/SKILL.md`
3. List it in `.claude-plugin/marketplace.json`
4. `claude plugin validate .` before pushing
