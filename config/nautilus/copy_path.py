"""Adds "Copy Path" to the right-click menu: under Copy for selected items, and at the bottom for the open folder.

Extensions can only add items to a fixed spot near the bottom, so the one under Copy is put into Nautilus's own menu
definition, which is overridden in memory at startup. If that fails, the item falls back to the usual spot.
"""
import os
import subprocess
import tempfile

import gi

gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, GObject, Nautilus

MENU = "/org/gnome/nautilus/menu/nautilus-files-view-context-menus.ui"
COPY = '<attribute name="action">view.copy</attribute></item>'
ITEM = '<item><attribute name="label">Copy Path</attribute><attribute name="action">app.copy-path</attribute></item>'
selected = []


def copy(files):
    paths = [f.get_location().get_path() or f.get_uri() for f in files]   # remote files without a local path give their address
    text = GLib.Bytes.new("\n".join(paths).encode("utf-8", "surrogateescape"))
    Gdk.Display.get_default().get_clipboard().set_content(Gdk.ContentProvider.new_union(
        [Gdk.ContentProvider.new_for_bytes(t, text) for t in ("text/plain;charset=utf-8", "text/plain")]))


def patch_menu():
    ui = Gio.resources_lookup_data(MENU, Gio.ResourceLookupFlags.NONE).get_data().decode()
    if ui.count(COPY) != 1:
        raise RuntimeError("Nautilus's menu has changed")
    with tempfile.TemporaryDirectory() as d:
        with open(f"{d}/menu.ui", "w") as f:
            f.write(ui.replace(COPY, COPY + ITEM))
        with open(f"{d}/menu.xml", "w") as f:
            f.write(f'<gresources><gresource prefix="{os.path.dirname(MENU)}">'
                    f'<file alias="{os.path.basename(MENU)}">menu.ui</file></gresource></gresources>')
        subprocess.run(["glib-compile-resources", f"--sourcedir={d}", f"--target={d}/menu.gresource", f"{d}/menu.xml"], check=True)
        with open(f"{d}/menu.gresource", "rb") as f:
            resource = Gio.Resource.new_from_data(GLib.Bytes.new(f.read()))
    action = Gio.SimpleAction.new("copy-path", None)
    action.connect("activate", lambda *_: copy(selected))
    Gio.Application.get_default().add_action(action)
    Gio.resources_register(resource)   # the newest registration of a path wins


try:
    patch_menu()
    patched = True
except Exception as e:
    print(f"copy_path: using the bottom of the menu: {e!r}")
    patched = False


class CopyPath(GObject.GObject, Nautilus.MenuProvider):
    def _menu(self, name, files):
        item = Nautilus.MenuItem(name=f"CopyPath::{name}", label="Copy Path")
        item.connect("activate", lambda _: copy(files))
        return [item]

    def get_file_items(self, files):   # called with the selection each time the menu is prepared
        selected[:] = files
        return self._menu("files", files) if files and not patched else []

    def get_background_items(self, folder):
        return self._menu("folder", [folder])
