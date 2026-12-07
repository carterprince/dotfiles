#!/bin/bash
# Keeps CUDA off the faulty unit in my RTX 3090 (GPC 5, TPC 4). See tpcmask.c.
# Safe to rerun. If that card is gone, this removes the fix instead.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
lib=/usr/local/lib64/libtpcmask.so check=/usr/local/bin/tpc-check
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

gcc -O2 -Wall -Wextra -shared -fPIC -fvisibility=hidden tpcmask.c -o "$tmp/lib.so" -ldl
gcc -O2 -Wall -Wextra tpc-check.c -o "$tmp/check" -ldl

if "$tmp/check" | grep -q "no longer needed"; then
	systemctl --user disable tpc-check.service 2>/dev/null || true
	systemctl --user unset-environment CUDA_INJECTION64_PATH || true
	# the setting goes first, so nothing points at a missing library
	sudo sh -c "sed -i '\\|^CUDA_INJECTION64_PATH=$lib\$|d' /etc/environment; rm -f $lib $check"
	echo "The faulty GPU is gone, so the fix was removed. Log out and back in."
	echo "You can also delete gpu-tpc-mask and its lines in setup.py and config.json from your dotfiles."
	exit
fi

sudo sh -c "install -D -m 755 $tmp/lib.so $lib && install -D -m 755 $tmp/check $check &&
	{ grep -qs '^CUDA_INJECTION64_PATH=' /etc/environment || echo CUDA_INJECTION64_PATH=$lib >> /etc/environment; }"
systemctl --user daemon-reload
systemctl --user enable tpc-check.service
CUDA_INJECTION64_PATH=$lib $check
echo "Installed. Log out and back in for it to apply everywhere."
