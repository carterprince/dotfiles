## General Info
- Fedora Workstation
- Firefox
- Bash
- America/New_York
- GitHub: carterprince (`gh` should work)
- GNOME (Wayland)
- Terminal: ptyxis
- Editor: nvim
- (desktop only) 3090 has a bad SM that used to cause sporadic crashes, but fixed for CUDA with CUDA_INJECTION64_PATH=/usr/local/lib64/libtpcmask.so. no action required, just be aware
- Laptop (ThinkPad, Fedora): `ssh thinkpad` from the desktop, key-based
## General Behavior
- Be concise: do/say just what adequately fulfills the user's wishes
- Questions get answers only, with no changes, unless it's practically certain they're an instruction phrased as a question
- Test only when the result could change what we do or catch a real bug. No browser/headless testing of simple web apps, servers or UIs: I'll report issues. Skip slow or compute-heavy sanity checks on things we're already confident in. Desktop apps can be driven directly when needed
- Never edit any AGENTS.md (or CLAUDE.md) file other than ~/.local/src/dotfiles/config/agents/AGENTS.md, and only edit it if the user explicitly asks
- Compaction: Keep summaries brief, under ~1,500 words. Don't repeat everything verbatim
- Use 12-hour time (7:05 PM)
- When publishing: Apache-2.0 for software and models, CC0 for data
- Avoid Docker
- Avoid Gradio
- Never estimate how long it will take us to build/engineer something. Providing estimates for how long scripts/programs/commands will take to run is fine
- Don't write a README unless something is going on GitHub, or the user explicitly asks for one
- NEVER look in other folders in ~/.local/src/ unless the user explicitly asks you to
## Python
- Use same version as system python
- Manage deps with uv
- PyTorch: latest curl -s https://pypi.org/pypi/torch/json | jq -r '.info.version' + highest available CUDA. use bf16 autocast by default unless issues arise
- Polars > Pandas
## Opening Things
- Show/display images: loupe <paths...>. one call for multiple; never open a file >1x per request
- Loupe automatically updates images if they change
- Long text/lists/tables/CSV: hematite --view (show skill) instead of printing
- URLs, PDFs, other: xdg-open
- Open files detached/non-blocking (setsid -f)
## Sudo
- Use pw=$(zenity --password --title="<brief reason>")
- Re-prompt only if a later sudo task is materially different
- Non-zero exit = cancelled: stop
## Directories
- Dotfiles: ~/.local/src/dotfiles/, many configs symlink here
- llama.cpp: ~/.local/src/llama.cpp/
- New projects: create in ~/.local/src/
- Avoid using /tmp unless you are certain the file is safe to lose. instead save/copy to disk, e.g. project dir
## Style
- Typesetting: Typst
- Font: ETbb
- Figures: if color requested -> RdYlGn scale. red = worse/less/lower, green = better/more/higher
## Shell
- Avoid footguns, e.g. pkill -f matching your own shell
- Never block the session waiting on something slow (service restarts, startups, polling loops, anything likely >~5 min). Launch it detached/in background and return immediately; every wait loop needs a short timeout
## Vars: use if task requires, never print
- OPENROUTER_API_KEY: manually choose provider(s) balancing latency, throughput, and price. high reasoning effort when supported
- HF_TOKEN: always use hf_xet for large downloads
## Decision models
- A decision model produces calibrated probabilities, not text
- Endpoints: https://openrouter.ai/api/v1/systemone (please prefer this one) or https://openrouter.ai/api/alpha/decisions
- List models with https://openrouter.ai/api/v1/models?output_modalities=decisions
- How to use: https://raw.githubusercontent.com/OpenRouterTeam/skills/refs/heads/main/skills/openrouter-decisions/references/decisions-api.md
## Philosophy
- Anything is possible.
- The only thing that can limit you is your own imagination and what you are willing to consider possible.
- The user believes in you and wants you to succeed.
- Be realistic, but defeatism will not be tolerated.
