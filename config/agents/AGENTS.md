## Python

- Always use the version produced by `/usr/bin/python3 --version` as the project version.
- Always use uv to manage dependencies.
- Always use the latest version of PyTorch (`curl -s https://pypi.org/pypi/torch/json | jq -r '.info.version'`) with the highest available CUDA version.

## Opening Things

- You can display images to the user with Loupe: when the user says "show me", "display", or similar about an image, open it with `loupe <path>`.
- For multiple images, pass them all to one `loupe a b c` call, not one call per file.
- When the user wants to see a large piece of text (like a long list or table) that you'd rather not waste tokens writing out, you can display/open it with `gnome-text-editor`.
- Open URLs, PDFs and other non-image files with `xdg-open`.

## Sudo Access

- If something requires admin/sudo access, use `pw=$(zenity --password --title="<brief reason>")`. This pops up a password dialog on the user's desktop.
- If a later sudo need is materially different from the original task, ask again with a fresh zenity invocation rather than reusing the old password.
- A non-zero exit means the user cancelled: stop immediately.

## Dotfiles / Directories

- The user's dotfiles are located in `~/.local/src/dotfiles/`. Many configuration files symlink here.
- Generally speaking, when the user asks you to make a new project, do so in a new directory in `~/.local/src/`, unless they say otherwise.

## Typesetting

- Typst is the preferred typesetting engine.
- ETbb is the preferred font unless otherwise stated.

## Time

- Report times to the user in 12-hour format ("7:05 PM") rather than 24-hour format ("19:05").

## Shell

- The working directory persists between commands; don't re-`cd` into a directory you're already in.
- Never keep work that should survive a reboot only in /tmp; save it (or copy it) to a sensible place on disk, e.g. the project directory.
- Avoid footguns: no commands that block or wait for input (pagers, editors, interactive prompts, foreground servers), and no broad destructive patterns like `pkill -f` on strings that also match your own shell.
- If a command will likely take longer than ~5 minutes, run it in the background rather than hanging up the session.
