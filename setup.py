#!/usr/bin/env python3
import os
from util import HOME, sh, cap, ok, cfg

sh("sudo -v")

# helper variables
DOTFILES = HOME + "/.local/src/dotfiles"

# create dirs
sh("mkdir -p $HOME/.local/share/icons")

# clean unwanted configs
sh('mv -n "$HOME/.bash_profile" "$HOME/.bash_profile.bak" || true')
sh('mv -n "$HOME/.bashrc" "$HOME/.bashrc.bak" || true')

# load config
distro = cap('grep "^ID=" /etc/os-release | cut -d= -f2').strip('"')
config = cfg("config.json")
packages = config["packages"]
is_desktop = ok("lspci | grep -i nvidia")

# install packages
distro_packages = " ".join(
    pkg
    for p in packages
    if distro in p and (not p.get("desktop") or is_desktop)
    for pkg in ([p[distro]] if isinstance(p[distro], str) else p[distro])
)
flatpaks = " ".join(p["flatpak"] for p in packages if "flatpak" in p)

if distro == "arch":
    sh(r'sudo sed -i "/\[multilib\]/,/Include/ s/^#//" /etc/pacman.conf')
    sh(f"sudo pacman -Syyu --noconfirm --needed {distro_packages}")
    sh("sudo pacman -R --noconfirm epiphany || true")
    sh("sudo pkgfile --update")
elif distro == "fedora":
    # Remove unused third-party repositories before refreshing package metadata.
    sh("sudo rm -f /etc/yum.repos.d/_copr:copr.fedorainfracloud.org:phracek:PyCharm.repo /etc/yum.repos.d/google-chrome.repo")
    sh('grep -q "max_parallel_downloads" /etc/dnf/dnf.conf || echo "max_parallel_downloads=10" | sudo tee -a /etc/dnf/dnf.conf')
    sh("flatpak remote-delete fedora --force || true")
    sh("sudo dnf upgrade --refresh -y")

    # codec stuff
    sh("sudo dnf install -y https://mirrors.rpmfusion.org/free/fedora/rpmfusion-free-release-$(rpm -E %fedora).noarch.rpm https://mirrors.rpmfusion.org/nonfree/fedora/rpmfusion-nonfree-release-$(rpm -E %fedora).noarch.rpm")
    sh("sudo dnf swap ffmpeg-free ffmpeg --allowerasing -y")
    sh("sudo dnf install mesa-va-drivers-freeworld -y")

    if is_desktop:
        sh("sudo dnf install -y akmod-nvidia xorg-x11-drv-nvidia-cuda")

    sh(f"sudo dnf install -y {distro_packages}")

sh("flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo")
sh(f"flatpak install -y --system flathub {flatpaks}")

# python/uv tools
tools = [p["uv"] for p in packages if "uv" in p]
for tool in tools:
    sh(f"uv tool install {tool}")

# Rust toolchain via rustup (~/.cargo, ~/.rustup); profile already puts ~/.cargo/bin on PATH
if distro == "fedora":
    sh("rustup-init -y --no-modify-path")
else:
    sh("rustup default stable")
os.environ["PATH"] = f"{HOME}/.cargo/bin:{os.environ['PATH']}"
sh("rustup target add x86_64-unknown-linux-musl")

# apps built from source (dependencies are in config.json)
for app in ["oxidance", "hematite", "newseum-rs", "recall"]:
    src = f"{HOME}/.local/src/{app}"
    if not ok(f"test -d {src}"):
        sh(f"git clone https://github.com/carterprince/{app} {src}")
    sh(f"{src}/install.sh")

sh("sudo systemctl enable gdm")
sh("sudo systemctl enable NetworkManager --now")
sh("curl -sL https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts | sudo tee /etc/hosts > /dev/null")

# symlink configs
for link in config["links"]:
    if link.get("desktop") and not is_desktop:
        continue
    src = DOTFILES + "/" + link["src"]
    dst = link["dst"].replace("~", HOME)
    if link.get("copy"):
        # Read at early boot, before /home is mounted, so a symlink there would dangle.
        sh(f'sudo install -D -m 644 "{src}" "{dst}"')
    elif link.get("sudo"):
        sh(f'sudo mkdir -p $(dirname "{dst}")')
        sh(f"sudo ln -sf {src} {dst}")
    else:
        sh(f'mkdir -p $(dirname "{dst}")')
        sh(f"ln -sfn {src} {dst}")
sh("sudo chmod 644 /etc/firefox/policies/policies.json")

# Keep CUDA off the faulty unit in my 3090 (does nothing on other GPUs, and removes itself if that card is gone)
if is_desktop:
    sh(f"{DOTFILES}/gpu-tpc-mask/install.sh")

# Apply the kernel keyboard mapping (Right Shift -> F14) before the dictation daemon opens the input devices.
sh("sudo systemd-hwdb update")
sh("sudo udevadm trigger --subsystem-match=input --sysname-match='event*'")
sh("sudo udevadm settle")

# Push-to-talk dictation: the cohere-rs daemon (github.com/carterprince/cohere-rs) with the fine-tuned Cohere
# Transcribe 2.0 Nano. Its CUDA engine where the CUDA toolkit is installed, its Vulkan engine elsewhere.
features = "" if ok("test -x /usr/local/cuda/bin/nvcc") else "--no-default-features --features vk"
sh(f"nice cargo install --locked --git https://github.com/carterprince/cohere-rs --root $HOME/.local {features}")
models = HOME + "/.local/share/cohere-rs/models"
model = "cohere-nano-carter-Q8_0.gguf"
sh(f'mkdir -p "{models}"')
sh(f'test -e "{models}/{model}" || curl -fsSL -o "{models}/{model}" '
   f'https://huggingface.co/carterprince/cohere-nano-carter/resolve/main/{model}')
# The daemon reads the hotkey straight from /dev/input (takes effect at next login)
sh("sudo usermod -aG input $USER")
# GNOME has no virtual keyboard protocol for wtype, so the paste keystroke goes through ydotool
sh("sudo udevadm control --reload && sudo udevadm trigger --name-match=uinput")
sh("systemctl --user daemon-reload")
sh("systemctl --user enable --now ydotoold")
# Retire earlier dictation apps
sh("systemctl --user disable --now voxtype handy mouse-ptt-remap 2>/dev/null || true")
sh("systemctl --user enable cohere-dictate")
sh("systemctl --user restart cohere-dictate")

# gsettings
for schema, settings in config["gsettings"].items():
    for key, val in settings.items():
        val = val.replace("$DOTFILES", DOTFILES)
        sh(f'gsettings set {schema} {key} "{val}"')

# mime stuff
for mimetype, app in config["associations"].items():
    sh(f"xdg-mime default {app} {mimetype}")

# GNOME Shell extensions from extensions.gnome.org: the Shell shows an Install dialog for each one (accept it).
# Long timeout so a dialog left open doesn't fail the call; failures/cancels don't stop the rest of setup.
for ext in config["extensions"]:
    if not ok(f'gnome-extensions info "{ext}"'):
        sh(f'busctl --user --timeout=300 call org.gnome.Shell.Extensions /org/gnome/Shell/Extensions '
           f'org.gnome.Shell.Extensions InstallRemoteExtension s "{ext}"', check=False)

# custom keybindings
keybindings = config["keybindings"]
for i, kb in enumerate(keybindings):
    path = f"org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom{i}/"
    sh(f'gsettings set {path} name "{kb["name"]}"')
    sh(f'gsettings set {path} command "{kb["command"]}"')
    sh(f'gsettings set {path} binding "{kb["binding"]}"')
kb_paths = "[" + ", ".join(
    f"'/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom{i}/'"
    for i in range(len(keybindings))
) + "]"
sh(f'gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "{kb_paths}"')

# Caps Lock is mapped to Escape in the kernel, so no GNOME Caps Lock option. ptt:norepeat (config/xkb, linked to
# ~/.config/xkb above) stops the push-to-talk key F14 from autorepeating, which made the pointer flicker in terminals.
sh("gsettings set org.gnome.desktop.input-sources xkb-options \"['ptt:norepeat']\"")

# visuals
sh("git clone https://github.com/Karmenzind/monaco-nerd-fonts /tmp/monaco-nerd-fonts || true")
sh("sudo cp -r /tmp/monaco-nerd-fonts/fonts/ /usr/share/fonts/monaco-nerd-fonts")
sh("sudo fc-cache -fv > /dev/null")
if distro != "fedora":
    sh('wget -O $HOME/.local/share/icons/org.gnome.Console.svg "https://gitlab.gnome.org/GNOME/console/-/raw/main/data/org.gnome.Console.svg?ref_type=heads&inline=false"')
    sh("sudo sed -i 's/Icon=org.gnome.Ptyxis/Icon=org.gnome.Console/' /usr/share/applications/org.gnome.Ptyxis.desktop")
    sh("sudo sed -i 's/Name=Ptyxis/Name=Terminal/' /usr/share/applications/org.gnome.Ptyxis.desktop")

# set monitor scale
monitor = cap("gdctl show | awk '/Monitor /{print $2; exit}'")
res = cap("gdctl show | grep -A1 'Current mode' | grep -oE '[0-9]+x[0-9]+' | head -n1")
mode = cap(f"gdctl show --modes | grep -oE '{res}@[0-9.]+' | sort -t@ -k2 -rn | head -n1")
print(mode)
width = int(res.split('x')[0])
scale = 2 if width >= 3840 else 1.2
sh(f"gdctl set --persistent --logical-monitor --primary --monitor {monitor} --mode {mode} --scale {scale}")

# firefox
sh("timeout 1s firefox --headless 2>/dev/null || true")
FF_PROFILE = cap('find $HOME/.config/mozilla/firefox -maxdepth 1 -type d -name "*.default-release" | head -n 1')
print("FF_PROFILE:", FF_PROFILE)
sh("curl -s -o- https://raw.githubusercontent.com/rafaelmardojai/firefox-gnome-theme/master/scripts/install-by-curl.sh | bash")
if FF_PROFILE:
    sh(f"cp {DOTFILES}/config/firefox/user.js {FF_PROFILE}/user.js")
    sh(f"mkdir -p {FF_PROFILE}/chrome")
    sh(f"cp {DOTFILES}/config/firefox/userChrome.css {FF_PROFILE}/chrome/userChrome.css")

# clean random junk
sh("sudo rm -f /usr/share/applications/{avahi-discover,bssh,bvnc,qvidcap,qv4l2,*openjdk,electron*}.desktop")
