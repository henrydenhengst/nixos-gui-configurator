"""GTK4/libadwaita-interface. Starten: python3 -m nixos_configurator gui

Links stel je voorkeuren in, rechts zie je meteen de Nix-bestanden die daaruit
komen. "Controleer" test de configuratie, "Schrijf uit" zet de bestanden in de
uitvoermap.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from .check import run_checks  # noqa: E402
from .generator import PrefsError, apply_command, generate, merge_defaults, next_steps, write_files  # noqa: E402
from .options import SCHEMA, is_visible  # noqa: E402

CONFIG_FILE = Path(GLib.get_user_config_dir()) / "nixos-configurator" / "preferences.json"


def load_saved_prefs() -> dict:
    try:
        return merge_defaults(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return merge_defaults({})


def save_prefs(prefs: dict) -> None:
    try:
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(prefs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError:
        pass  # voorkeuren bewaren is een gemak, geen vereiste


def esc(text: str) -> str:
    return GLib.markup_escape_text(text)


class Window(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application) -> None:
        super().__init__(application=app, title="NixOS Configurator", default_width=1240, default_height=800)
        self.prefs = load_saved_prefs()
        self.rows: dict[str, Gtk.Widget] = {}
        self.files: list = []
        self._refresh_id = 0
        self._updating_files = False

        self.toasts = Adw.ToastOverlay()
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(self._build_header())
        toolbar.set_content(self._build_body())
        self.toasts.set_child(toolbar)
        self.set_content(self.toasts)

        self.update_visibility()
        self.refresh_preview()
        self.connect("close-request", self.on_close)

    # ------------------------------------------------------------ opbouw

    def _build_header(self) -> Adw.HeaderBar:
        header = Adw.HeaderBar()
        toggle = Gtk.ToggleButton(label="Voorbeeld", active=True)
        toggle.connect("toggled", lambda b: self.preview_box.set_visible(b.get_active()))
        header.pack_start(toggle)

        write = Gtk.Button(label="Schrijf uit")
        write.add_css_class("suggested-action")
        write.connect("clicked", self.on_write)
        header.pack_end(write)

        self.check_button = Gtk.Button(label="Controleer")
        self.check_button.connect("clicked", self.on_check)
        header.pack_end(self.check_button)
        return header

    def _build_body(self) -> Gtk.Paned:
        stack = Gtk.Stack(hexpand=True, vexpand=True)
        for group in SCHEMA:
            stack.add_titled(self._build_page(group), group.id, group.title)
        sidebar = Gtk.StackSidebar(stack=stack)
        sidebar.set_size_request(190, -1)

        left = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        left.append(sidebar)
        left.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
        left.append(stack)

        self.file_model = Gtk.StringList()
        self.dropdown = Gtk.DropDown(model=self.file_model, margin_top=8, margin_bottom=8, margin_start=8, margin_end=8)
        self.dropdown.connect("notify::selected", self.on_file_selected)

        self.buffer = Gtk.TextBuffer()
        view = Gtk.TextView(
            buffer=self.buffer,
            editable=False,
            cursor_visible=False,
            monospace=True,
            top_margin=8,
            bottom_margin=8,
            left_margin=12,
            right_margin=12,
        )
        scroll = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        scroll.set_child(view)

        self.preview_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.preview_box.append(self.dropdown)
        self.preview_box.append(Gtk.Separator())
        self.preview_box.append(scroll)

        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, position=620)
        paned.set_start_child(left)
        paned.set_end_child(self.preview_box)
        paned.set_resize_start_child(True)
        paned.set_resize_end_child(True)
        paned.set_shrink_start_child(False)
        paned.set_shrink_end_child(False)
        return paned

    def _build_page(self, group) -> Adw.PreferencesPage:
        page = Adw.PreferencesPage()
        sections: dict[str, Adw.PreferencesGroup] = {}
        for f in group.fields:
            if f.section not in sections:
                pg = Adw.PreferencesGroup()
                if f.section:
                    pg.set_title(esc(f.section))
                page.add(pg)
                sections[f.section] = pg
            row = self._make_row(f)
            self.rows[f.key] = row
            sections[f.section].add(row)
        return page

    def _make_row(self, f) -> Gtk.Widget:
        value = self.prefs[f.key]
        if f.kind == "bool":
            row = Adw.SwitchRow(title=esc(f.label), subtitle=esc(f.help))
            row.set_active(bool(value))
            row.connect("notify::active", lambda r, _p, k=f.key: self.on_change(k, r.get_active()))
        elif f.kind == "text":
            row = Adw.EntryRow(title=esc(f.label))
            row.set_text(str(value))
            if f.help:
                row.set_tooltip_text(f.help)
            row.connect("changed", lambda r, k=f.key: self.on_change(k, r.get_text()))
        else:
            values = [c[0] for c in f.choices]
            row = Adw.ComboRow(title=esc(f.label), subtitle=esc(f.help))
            row.set_model(Gtk.StringList.new([c[1] for c in f.choices]))
            row.set_selected(values.index(value) if value in values else 0)
            row.connect(
                "notify::selected",
                lambda r, _p, k=f.key, vals=values: self.on_change(k, vals[r.get_selected()]),
            )
        return row

    # --------------------------------------------------------- reageren

    def on_change(self, key: str, value) -> None:
        self.prefs[key] = value
        self.update_visibility()
        if self._refresh_id:
            GLib.source_remove(self._refresh_id)
        self._refresh_id = GLib.timeout_add(250, self.refresh_preview)

    def update_visibility(self) -> None:
        for group in SCHEMA:
            for f in group.fields:
                if f.visible_if:
                    self.rows[f.key].set_visible(is_visible(f, self.prefs))

    def refresh_preview(self) -> bool:
        self._refresh_id = 0
        previous = self._selected_name()
        try:
            self.files = generate(self.prefs)
        except PrefsError as exc:
            self.files = []
            self._set_file_names([])
            self.buffer.set_text("Er is iets niet in orde:\n\n" + "\n".join(f"  - {e}" for e in exc.errors))
            return GLib.SOURCE_REMOVE
        names = [f.path for f in self.files]
        self._set_file_names(names)
        if previous in names:
            self.dropdown.set_selected(names.index(previous))
        self.on_file_selected()
        return GLib.SOURCE_REMOVE

    def _set_file_names(self, names: list[str]) -> None:
        self._updating_files = True
        self.file_model.splice(0, self.file_model.get_n_items(), names)
        self._updating_files = False

    def _selected_name(self) -> str | None:
        item = self.dropdown.get_selected_item()
        return item.get_string() if item else None

    def on_file_selected(self, *_args) -> None:
        if self._updating_files:
            return
        name = self._selected_name()
        for f in self.files:
            if f.path == name:
                self.buffer.set_text(f.content)
                return

    # ------------------------------------------------------------ acties

    def alert(self, heading: str, body: str) -> None:
        if hasattr(Adw, "AlertDialog"):
            dialog = Adw.AlertDialog(heading=heading, body=body)
            dialog.add_response("ok", "OK")
            dialog.present(self)
        else:
            dialog = Adw.MessageDialog(transient_for=self, heading=heading, body=body)
            dialog.add_response("ok", "OK")
            dialog.present()

    def on_write(self, _button) -> None:
        try:
            files = generate(self.prefs)
        except PrefsError as exc:
            self.alert("Kan niet uitschrijven", "\n".join(f"- {e}" for e in exc.errors))
            return
        out = Path(os.path.expanduser(self.prefs["output_dir"].strip()))
        try:
            report = write_files(files, out, self.prefs)
        except OSError as exc:
            self.alert("Schrijven mislukt", str(exc))
            return
        save_prefs(self.prefs)
        command = apply_command(out, self.prefs)
        self.get_clipboard().set(command)
        steps = next_steps(self.prefs)
        after = "\n\nDaarna:\n" + "\n".join(f"- {t}" for t in steps) if steps else ""
        self.alert(
            "Uitgeschreven",
            f"{report.summary()}\n\nToepassen met (staat op je klembord):\n{command}{after}\n\n"
            "Tip: draai eerst 'Controleer' als je dat nog niet deed.",
        )

    def on_check(self, button) -> None:
        button.set_sensitive(False)
        self.toasts.add_toast(Adw.Toast.new("Bezig met controleren..."))
        prefs = dict(self.prefs)

        def work() -> None:
            try:
                result = run_checks(prefs)
                heading = "Controle geslaagd" if result.ok else "Controle mislukt"
                body = result.text
            except PrefsError as exc:
                heading, body = "Controle mislukt", "\n".join(exc.errors)
            except Exception as exc:  # noqa: BLE001 - alles melden in de GUI
                heading, body = "Controle mislukt", str(exc)
            GLib.idle_add(self.on_check_done, button, heading, body[-3500:])

        threading.Thread(target=work, daemon=True).start()

    def on_check_done(self, button, heading: str, body: str) -> bool:
        button.set_sensitive(True)
        self.alert(heading, body)
        return GLib.SOURCE_REMOVE

    def on_close(self, *_args) -> bool:
        save_prefs(self.prefs)
        return False


def main() -> int:
    Adw.init()
    app = Adw.Application(application_id="dev.nixosconfigurator.App")
    app.connect("activate", lambda a: Window(a).present())
    return app.run(None)
