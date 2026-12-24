# The window, as Sona builds it (sonobus.nix in Sona), for the tests:
#   nix build -f tests/window.nix -o SOMEWHERE
# The test names the SonoBus program itself (SONA_SONOBUS_BIN), so it is
# not set here.
let
  nixpkgs = fetchTarball {
    # the nixpkgs of Sona's SonoBus (its flake.lock)
    url = "https://github.com/NixOS/nixpkgs/archive/d4f25a3e562008648d45bcf2d70bcc7422cad84e.tar.gz";
    sha256 = "sha256-x9sADJvoVG0L6RejZB+/BB4YiGZFBZrfTlhF4uBq1tQ=";
  };
in
{ pkgs ? import nixpkgs { system = "x86_64-linux"; } }:
let
  python = pkgs.python3.withPackages (ps: [ ps.pygobject3 ]);
in
pkgs.stdenv.mkDerivation {
  pname = "sona-sonobus-window-test";
  version = "0";
  src = pkgs.lib.cleanSource ../.;
  nativeBuildInputs = [ pkgs.gobject-introspection pkgs.wrapGAppsHook3 ];
  buildInputs = [ pkgs.gtk3 python ];
  dontBuild = true;
  installPhase = "install -Dm755 sona-sonobus $out/bin/sona-sonobus";
  postFixup = ''
    sed -i '1s|.*|#!${python}/bin/python3|' $out/bin/.sona-sonobus-wrapped
  '';
}
