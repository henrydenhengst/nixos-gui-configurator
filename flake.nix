# Starten zonder iets te installeren:
#
#   nix --extra-experimental-features "nix-command flakes" run github:henrydenhengst/nixos-gui-configurator
#
# Ontwikkelen:  nix develop   (daarna: python3 -m nixos_configurator)
{
  description = "NixOS Configurator: kies je voorkeuren in een venster en krijg nette NixOS-bestanden";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in
    {
      packages = forAllSystems (pkgs:
        let
          python = pkgs.python3.withPackages (ps: [ ps.pygobject3 ]);
          nixos-configurator = pkgs.stdenv.mkDerivation {
            pname = "nixos-configurator";
            version = "0.1.0";
            src = ./.;

            # wrapGAppsHook4 zorgt dat GTK 4 en libadwaita gevonden worden.
            nativeBuildInputs = [ pkgs.wrapGAppsHook4 pkgs.gobject-introspection ];
            buildInputs = [ pkgs.gtk4 pkgs.libadwaita pkgs.gsettings-desktop-schemas ];

            dontBuild = true;

            installPhase = ''
              runHook preInstall

              mkdir -p $out/lib/nixos-configurator $out/bin $out/share/applications
              cp -r nixos_configurator $out/lib/nixos-configurator/

              cat > $out/bin/nixos-configurator <<EOF
              #!${python}/bin/python3
              import sys
              sys.path.insert(0, "$out/lib/nixos-configurator")
              from nixos_configurator.cli import main
              sys.exit(main())
              EOF
              chmod +x $out/bin/nixos-configurator

              cat > $out/share/applications/nixos-configurator.desktop <<EOF
              [Desktop Entry]
              Type=Application
              Name=NixOS Configurator
              Comment=Stel je NixOS-configuratie samen
              Exec=$out/bin/nixos-configurator gui
              Icon=preferences-system
              Categories=System;Settings;
              EOF

              runHook postInstall
            '';

            meta = {
              description = "GUI die nette, modulaire NixOS-configuratiebestanden uitschrijft";
              mainProgram = "nixos-configurator";
              platforms = systems;
            };
          };
        in
        {
          inherit nixos-configurator;
          default = nixos-configurator;
        });

      apps = forAllSystems (pkgs: {
        default = {
          type = "app";
          program = "${self.packages.${pkgs.stdenv.hostPlatform.system}.default}/bin/nixos-configurator";
        };
      });

      devShells = forAllSystems (pkgs: {
        default = import ./shell.nix { inherit pkgs; };
      });
    };
}
