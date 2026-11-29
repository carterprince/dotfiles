## General Info
- Fedora Workstation
- Firefox
- Bash
- America/New_York
- GitHub: carterprince (`gh` should work)
- GNOME (Wayland)
- Terminal: ptyxis
- Editor: nvim
## General Behavior
- Be concise: do/say just what adequately fulfills the user's wishes
- Compaction: Keep summaries brief, under ~1,500 words. Don't repeat everything verbatim
- Use 12-hour time (7:05 PM)
- When publishing: Apache-2.0 for software and models, CC0 for data
- Avoid docker
- Never estimate how long it will take us to build/engineer something. Providing estimates for how long scripts/programs/commands will take to run is fine
## Python
- Use same version as system python
- Manage deps with uv
- PyTorch: latest curl -s https://pypi.org/pypi/torch/json | jq -r '.info.version' + highest available CUDA
- Polars > Pandas
## Opening Things
- Show/display images: loupe <paths...>. one call for multiple; never open a file >1x per request
- Long text/lists/tables: gnome-text-editor instead of printing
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
- Run any commands likely taking >~5 min in background
## Vars: use if task requires, never print
- OPENROUTER_API_KEY: manually choose provider(s) balancing latency, throughput, and price. high reasoning effort when supported
- HF_TOKEN
## Decision models
- A decision model produces calibrated probabilities, not text
- Endpoints: https://openrouter.ai/api/v1/systemone (preferred) or https://openrouter.ai/api/alpha/decisions
- List models with https://openrouter.ai/api/v1/models?output_modalities=decisions
- How to use: https://raw.githubusercontent.com/OpenRouterTeam/skills/refs/heads/main/skills/openrouter-decisions/references/decisions-api.md
