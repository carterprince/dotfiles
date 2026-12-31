#!/usr/bin/env python3
"""Set up this machine from the dotfiles.

Setup is a list of independent steps. A failing step is reported and the rest still run; only steps that depend on
a failed step are skipped. A summary at the end lists what passed, failed and was skipped.

    ./setup.py                 run every step
    ./setup.py keybindings xkb run just these steps
    ./setup.py --list          list the steps
"""
import os
import sys
import traceback
from util import HOME, sh, cap, ok, cfg

DOTFILES = HOME + "/.local/src/dotfiles"
distro = cap('grep "^ID=" /etc/os-release | cut -d= -f2').strip('"')
config = cfg(DOTFILES + "/config.json")
packages = config["packages"]
is_desktop = ok("lspci | grep -i nvidia")
# What my machines call each other (config.json "hosts"): the one with the NVIDIA card is the desktop.
hostname = config["hosts"]["desktop" if is_desktop else "laptop"]
peers = [h for h in config["hosts"].values() if h != hostname]

STEPS = []  # (name, function, dependencies, needs sudo)


def step(name, deps=(), sudo=False):
    def register(fn):
        STEPS.append((name, fn, tuple(deps), sudo))
        return fn
    return register


@step("prep")
def prep():
    sh("mkdir -p $HOME/.local/share/icons")
    # clean unwanted configs
    sh('mv -n "$HOME/.bash_profile" "$HOME/.bash_profile.bak" || true')
    sh('mv -n "$HOME/.bashrc" "$HOME/.bashrc.bak" || true')


@step("hostname", sudo=True)
def set_hostname():
    if cap("hostname -s") != hostname:
        sh(f"sudo hostnamectl hostname {hostname}")


@step("packages", sudo=True)
def install_packages():
    distro_packages = " ".join(
        pkg
        for p in packages
        if distro in p and (not p.get("desktop") or is_desktop)
        for pkg in ([p[distro]] if isinstance(p[distro], str) else p[distro])
    )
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


@step("flatpaks")
def flatpaks():
    apps = " ".join(p["flatpak"] for p in packages if "flatpak" in p)
    sh("flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo")
    # --system flathub: a user-level flathub remote would otherwise make the install ask which remote to use
    sh(f"flatpak install -y --system flathub {apps}")


@step("uv-tools")
def uv_tools():
    for tool in (p["uv"] for p in packages if "uv" in p):
        sh(f"uv tool install {tool}")


@step("rust")
def rust():
    # Rust toolchain via rustup (~/.cargo, ~/.rustup); profile already puts ~/.cargo/bin on PATH
    if distro == "fedora":
        sh("rustup-init -y --no-modify-path")
    else:
        sh("rustup default stable")
    sh("rustup target add x86_64-unknown-linux-musl")


# later steps run cargo even when "rust" was skipped because it already ran on an earlier setup
os.environ["PATH"] = f"{HOME}/.cargo/bin:{os.environ['PATH']}"


@step("apps", deps=["rust"])
def apps():
    # apps built from source (dependencies are in config.json)
    for app in ["oxidance", "hematite", "newseum-rs", "recall"]:
        src = f"{HOME}/.local/src/{app}"
        if not ok(f"test -d {src}"):
            sh(f"git clone https://github.com/carterprince/{app} {src}")
        sh(f"{src}/install.sh")


@step("services", sudo=True)
def services():
    sh("sudo systemctl enable gdm")
    sh("sudo systemctl enable NetworkManager --now")
    sh("curl -sL https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts | sudo tee /etc/hosts > /dev/null")


@step("links", sudo=True)
def links():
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


@step("gpu-tpc-mask", sudo=True)
def gpu_tpc_mask():
    # Keep CUDA off the faulty unit in my 3090 (does nothing on other GPUs, and removes itself if that card is gone)
    if is_desktop:
        sh(f"{DOTFILES}/gpu-tpc-mask/install.sh")


@step("hwdb", deps=["links"], sudo=True)
def hwdb():
    # Apply the kernel key mappings (Right Shift and the mouse's forward button -> F14, its back button -> Enter)
    # before the dictation daemon opens the input devices.
    sh("sudo systemd-hwdb update")
    sh("sudo udevadm trigger --subsystem-match=input --sysname-match='event*'")
    sh("sudo udevadm settle")


@step("resolved", deps=["links"], sudo=True)
def resolved():
    # LAN names: answer for this machine's hostname (LLMNR + mDNS), so other machines reach it as plain "thinkpad"
    # or "thinkpad.local" instead of an IP (config/systemd/resolved/mdns.conf).
    sh("sudo systemctl restart systemd-resolved")


@step("ssh", deps=["hostname", "links"], sudo=True)
def ssh():
    # Key logins between my machines. Each makes its own key and the keys stay on the machines: a new one is let in
    # by typing the other machine's password once (ssh-copy-id), then trusts that machine back over the same login.
    # A machine that is off is skipped: run ./setup.py ssh again once it is up.
    sh("sudo systemctl enable --now sshd")
    sh("install -d -m 700 ~/.ssh && touch ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys")
    sh('test -f ~/.ssh/id_ed25519 || ssh-keygen -q -t ed25519 -N "" -f ~/.ssh/id_ed25519 -C "$USER@$(hostname -s)"')
    failed = []
    for peer in peers:
        probe = f"ssh -o ConnectTimeout=5 -o BatchMode=yes {peer}"
        if not ok(f"{probe} true"):
            if not ok(f"{probe} -o PreferredAuthentications=none true 2>&1 | grep -q 'Permission denied'"):
                print(f"{peer} is not reachable (off, or not set up yet): skipped")
                continue
            # A reinstalled machine: forget its old host key here, and ours there.
            sh(f"ssh-keygen -R {peer} >/dev/null 2>&1 || true")
            print(f"Letting this machine log in to {peer}: type {peer}'s password")
            if not ok(f"ssh-copy-id -o StrictHostKeyChecking=accept-new {peer} >/dev/null 2>&1 </dev/tty"):
                failed.append(peer)
                continue
            sh(f"{probe} 'ssh-keygen -R {hostname} >/dev/null 2>&1; true'")
        # ...and let it log in here.
        key = cap(f"{probe} 'cat ~/.ssh/id_ed25519.pub 2>/dev/null'")
        if key and key not in open(HOME + "/.ssh/authorized_keys").read():
            with open(HOME + "/.ssh/authorized_keys", "a") as f:
                f.write(key + "\n")
    if failed:
        raise RuntimeError(f"could not log in to {', '.join(failed)}")


@step("dictation", deps=["rust", "links", "hwdb"], sudo=True)
def dictation():
    # Push-to-talk dictation: the cohere-rs daemon (github.com/carterprince/cohere-rs) with the fine-tuned Cohere
    # Transcribe 2.0 Nano. Its CUDA engine and Q8_0 weights where the CUDA toolkit is installed, its Vulkan engine
    # and the smaller Q4_K_M weights elsewhere.
    cuda = ok("test -x /usr/local/cuda/bin/nvcc")
    features = "" if cuda else "--no-default-features --features vk"
    # cargo refuses to replace a binary it didn't install itself; --force adopts one installed by hand
    force = "" if ok("cargo install --list --root $HOME/.local | grep -q '^cohere-rs '") else "--force"
    sh(f"nice cargo install --locked {force} --git https://github.com/carterprince/cohere-rs --root $HOME/.local {features}")
    models = HOME + "/.local/share/cohere-rs/models"
    model = "cohere-nano-carter-Q8_0.gguf" if cuda else "cohere-nano-carter-Q4_K_M.gguf"
    sh(f'mkdir -p "{models}"')
    sh(f'test -e "{models}/{model}" || curl -fsSL -o "{models}/{model}" '
       f'https://huggingface.co/carterprince/cohere-nano-carter/resolve/main/{model}')
    dropin = HOME + "/.config/systemd/user/cohere-dictate.service.d/model.conf"
    if cuda:
        sh(f'rm -f "{dropin}"')
    else:  # the unit runs Q8_0; point it at Q4_K_M
        sh(f'mkdir -p "$(dirname "{dropin}")"')
        sh(f"printf '[Service]\\nExecStart=\\nExecStart=%%h/.local/bin/cohere-rs daemon -m %%h/.local/share/cohere-rs/models/{model}\\n' > \"{dropin}\"")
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


@step("claude-sync", deps=["links", "ssh"])
def claude_sync():
    # Claude Code chats kept the same on all my machines (bin/claude-sync)
    sh("systemctl --user daemon-reload")
    sh("systemctl --user enable claude-sync")
    sh("systemctl --user restart claude-sync")


@step("gsettings")
def gsettings():
    for schema, settings in config["gsettings"].items():
        for key, val in settings.items():
            val = val.replace("$DOTFILES", DOTFILES)
            sh(f'gsettings set {schema} {key} "{val}"')


@step("mime")
def mime():
    for mimetype, app in config["associations"].items():
        sh(f"xdg-mime default {app} {mimetype}")


@step("extensions")
def extensions():
    # GNOME Shell extensions from extensions.gnome.org: the Shell shows an Install dialog for each one (accept it).
    # Long timeout so a dialog left open doesn't fail the call; a cancelled one doesn't fail the step.
    for ext in config["extensions"]:
        if not ok(f'gnome-extensions info "{ext}"'):
            sh(f'busctl --user --timeout=300 call org.gnome.Shell.Extensions /org/gnome/Shell/Extensions '
               f'org.gnome.Shell.Extensions InstallRemoteExtension s "{ext}"', check=False)


@step("keybindings")
def keybindings():
    kbs = config["keybindings"]
    for i, kb in enumerate(kbs):
        path = f"org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom{i}/"
        sh(f'gsettings set {path} name "{kb["name"]}"')
        sh(f'gsettings set {path} command "{kb["command"]}"')
        sh(f'gsettings set {path} binding "{kb["binding"]}"')
    kb_paths = "[" + ", ".join(
        f"'/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom{i}/'" for i in range(len(kbs))
    ) + "]"
    sh(f'gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "{kb_paths}"')


@step("xkb", deps=["links"])
def xkb():
    # Caps Lock is mapped to Escape in the kernel (and Escape to Enter), so no GNOME Caps Lock option. ptt:norepeat (config/xkb, linked to
    # ~/.config/xkb) stops the push-to-talk key F14 from autorepeating, which made the pointer flicker in terminals.
    sh("gsettings set org.gnome.desktop.input-sources xkb-options \"['ptt:norepeat']\"")


@step("fonts", sudo=True)
def fonts():
    sh("git clone https://github.com/Karmenzind/monaco-nerd-fonts /tmp/monaco-nerd-fonts || true")
    sh("sudo cp -r /tmp/monaco-nerd-fonts/fonts/ /usr/share/fonts/monaco-nerd-fonts")
    sh("sudo fc-cache -fv > /dev/null")
    if distro != "fedora":
        sh('wget -O $HOME/.local/share/icons/org.gnome.Console.svg "https://gitlab.gnome.org/GNOME/console/-/raw/main/data/org.gnome.Console.svg?ref_type=heads&inline=false"')
        sh("sudo sed -i 's/Icon=org.gnome.Ptyxis/Icon=org.gnome.Console/' /usr/share/applications/org.gnome.Ptyxis.desktop")
        sh("sudo sed -i 's/Name=Ptyxis/Name=Terminal/' /usr/share/applications/org.gnome.Ptyxis.desktop")


@step("monitor")
def monitor():
    mon = cap("gdctl show | awk '/Monitor /{print $2; exit}'")
    res = cap("gdctl show | grep -A1 'Current mode' | grep -oE '[0-9]+x[0-9]+' | head -n1")
    mode = cap(f"gdctl show --modes | grep -oE '{res}@[0-9.]+' | sort -t@ -k2 -rn | head -n1")
    print(mode)
    scale = 2 if int(res.split("x")[0]) >= 3840 else 1.2
    sh(f"gdctl set --persistent --logical-monitor --primary --monitor {mon} --mode {mode} --scale {scale}")


@step("firefox")
def firefox():
    sh("timeout 1s firefox --headless 2>/dev/null || true")
    profile = cap('find $HOME/.config/mozilla/firefox -maxdepth 1 -type d -name "*.default-release" | head -n 1')
    print("FF_PROFILE:", profile)
    # latest code, not the latest release: releases lag behind Fedora's Firefox and break
    sh("d=$(mktemp -d) && git clone --depth 1 https://github.com/rafaelmardojai/firefox-gnome-theme $d && cd $d && rm -rf .git && bash scripts/auto-install.sh; rm -rf $d")
    if profile:
        sh(f"cp {DOTFILES}/config/firefox/user.js {profile}/user.js")
        sh(f"mkdir -p {profile}/chrome")
        sh(f"cp {DOTFILES}/config/firefox/userChrome.css {profile}/chrome/userChrome.css")


@step("cleanup", sudo=True)
def cleanup():
    # clean random junk
    sh("sudo rm -f /usr/share/applications/{avahi-discover,bssh,bvnc,qvidcap,qv4l2,*openjdk,electron*}.desktop")


def main():
    names = [s[0] for s in STEPS]
    args = sys.argv[1:]
    if "--list" in args:
        print("\n".join(f"{n}{' (sudo)' if su else ''}{' after ' + ', '.join(d) if d else ''}" for n, _, d, su in STEPS))
        return 0
    unknown = [a for a in args if a not in names]
    if unknown:
        sys.exit(f"unknown step(s): {', '.join(unknown)}; see --list")
    selected = args or names
    if any(su for n, _, _, su in STEPS if n in selected):
        sh("sudo -v")

    status = {}
    for name, fn, deps, _ in STEPS:
        if name not in selected:
            continue
        bad = [d for d in deps if status.get(d) in ("failed", "skipped")]
        if bad:
            status[name] = "skipped"
            print(f"\n=== {name}: skipped ({', '.join(bad)} did not succeed)", flush=True)
            continue
        print(f"\n=== {name}", flush=True)
        try:
            fn()
            status[name] = "ok"
        except Exception:
            traceback.print_exc()
            status[name] = "failed"

    print("\n=== summary")
    for name in selected:
        print(f"  {status[name]:8} {name}")
    return 1 if any(v != "ok" for v in status.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
