# Starten (op NixOS):  nix-shell --run "python3 -m nixos_configurator"
{ pkgs ? import <nixpkgs> { } }:

pkgs.mkShell {
  nativeBuildInputs = [
    pkgs.wrapGAppsHook4
    pkgs.gobject-introspection
  ];
  buildInputs = [
    pkgs.gtk4
    pkgs.libadwaita
    pkgs.gsettings-desktop-schemas
    (pkgs.python3.withPackages (ps: [ ps.pygobject3 ]))
  ];
}
