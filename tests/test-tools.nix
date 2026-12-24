# The programs the window's tests need, in one folder (bin/ goes first on
# PATH; libexec/ has the accessibility bus):
#   nix build -f tests/test-tools.nix -o SOMEWHERE
# python3 has PyGObject and pyatspi, to read the window as a screen reader
# does.
let
  nixpkgs = fetchTarball {
    # the nixpkgs of Sona's SonoBus (its flake.lock)
    url = "https://github.com/NixOS/nixpkgs/archive/d4f25a3e562008648d45bcf2d70bcc7422cad84e.tar.gz";
    sha256 = "sha256-x9sADJvoVG0L6RejZB+/BB4YiGZFBZrfTlhF4uBq1tQ=";
  };
in
{ pkgs ? import nixpkgs { system = "x86_64-linux"; } }:
let
  python = pkgs.python3.withPackages (ps: [ ps.pygobject3 ps.pyatspi ]);
  typelibs = pkgs.lib.makeSearchPath "lib/girepository-1.0"
    [ pkgs.at-spi2-core pkgs.glib.out pkgs.gobject-introspection ];
  tools = [
    { pkg = pkgs.xvfb; names = [ "Xvfb" ]; }
    { pkg = pkgs.xdotool; names = [ "xdotool" ]; }
    { pkg = pkgs.dbus; names = [ "dbus-run-session" "dbus-daemon" ]; }
    { pkg = pkgs.pipewire; names = [ "pipewire" "pipewire-pulse" ]; }
    { pkg = pkgs.wireplumber; names = [ "wireplumber" ]; }
    { pkg = pkgs.pulseaudio; names = [ "pactl" "pacat" "parec" ]; }
    { pkg = pkgs.bubblewrap; names = [ "bwrap" ]; }
  ];
in
pkgs.runCommand "sonobus-window-test-tools" { nativeBuildInputs = [ pkgs.makeWrapper ]; } ''
  mkdir -p $out/bin $out/libexec $out/share
  makeWrapper ${python}/bin/python3 $out/bin/python3 --set GI_TYPELIB_PATH ${typelibs}
  ${pkgs.lib.concatMapStrings (t:
    pkgs.lib.concatMapStrings (n: "ln -s ${t.pkg}/bin/${n} $out/bin/${n}\n") t.names) tools}
  ln -s ${pkgs.at-spi2-core}/libexec/at-spi-bus-launcher $out/libexec/
  ln -s ${pkgs.dbus}/share/dbus-1 $out/share/dbus-1
''
