%global cul_version 0.7.75
%global uuid waechter@mordulab.bid
%global cul_uuid computer-use-linux@avifenesh.dev

Name:           desktop-waechter
Version:        0.3.0
Release:        1%{?dist}
Summary:        Approval gate and emergency stop for AI control of the GNOME desktop
# desktop-waechter and computer-use-linux are MIT, the rest are Rust packages
# compiled into computer-use-linux. Their texts are in LICENSES.crates.
License:        MIT AND Apache-2.0 AND BSD-2-Clause AND BSD-3-Clause AND Zlib AND Unicode-3.0 AND (MIT OR Apache-2.0) AND (Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT) AND (MIT OR Apache-2.0 OR Zlib) AND (BSD-3-Clause OR Apache-2.0) AND (0BSD OR MIT OR Apache-2.0) AND (Unlicense OR MIT)
URL:            https://github.com/mordu646/desktop-waechter
Source0:        %{name}-%{version}.tar.gz
Source1:        computer-use-linux-%{cul_version}-vendored.tar.xz
ExclusiveArch:  x86_64 aarch64

BuildRequires:  cargo >= 1.95
BuildRequires:  rust >= 1.95
BuildRequires:  gcc
BuildRequires:  desktop-file-utils
BuildRequires:  libappstream-glib
BuildRequires:  python3
Requires:       python3
Requires:       python3-gobject
Requires:       python3-pillow
Requires:       gtk4
Requires:       hicolor-icon-theme
Requires:       libadwaita
Requires:       at-spi2-core
Requires:       libei
Requires:       libxkbcommon
Requires:       libnotify
Requires:       pipewire-libs
Requires:       xdg-desktop-portal
Requires:       xdg-desktop-portal-gnome
Requires:       gnome-shell >= 51
Provides:       bundled(computer-use-linux) = %{cul_version}

%description
Desktop-Wächter lets Claude Code operate single applications on a GNOME Wayland
desktop, but only after the user approved each application. It shows when
control is active, asks again every ten minutes, logs without typed text and has
an emergency stop that works without Claude. It is no sandbox: programs with
terminal access can bypass it.

%prep
%autosetup
%setup -q -T -D -a 1
sed -i 's|@NOTAUS@|%{_datadir}/%{name}/notaus.sh|' erweiterung/%{uuid}/extension.js

%build
cd computer-use-linux-%{cul_version}
export RUSTFLAGS="%{?build_rustflags}"
cargo build --release --offline --locked --bin computer-use-linux

%install
install -d %{buildroot}%{_datadir}/%{name} %{buildroot}%{_datadir}/gnome-shell/extensions
install -pm 0644 regeln.py portal.py fenster.py %{buildroot}%{_datadir}/%{name}/
install -pm 0755 waechter.py elemente.py mcp_server.py notaus.sh desktop-waechter %{buildroot}%{_datadir}/%{name}/
install -Dpm 0755 computer-use-linux-%{cul_version}/target/release/computer-use-linux %{buildroot}%{_libexecdir}/%{name}/computer-use-linux
cp -pr erweiterung/%{uuid} %{buildroot}%{_datadir}/gnome-shell/extensions/
cp -pr computer-use-linux-%{cul_version}/gnome-shell-extension/%{cul_uuid} %{buildroot}%{_datadir}/gnome-shell/extensions/
install -d %{buildroot}%{_bindir}
ln -s ../share/%{name}/desktop-waechter %{buildroot}%{_bindir}/desktop-waechter
install -Dpm 0644 data/bid.mordulab.DesktopWaechter.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/bid.mordulab.DesktopWaechter.svg
desktop-file-install --dir %{buildroot}%{_datadir}/applications packaging/bid.mordulab.DesktopWaechter.desktop
install -Dpm 0644 packaging/bid.mordulab.DesktopWaechter.metainfo.xml %{buildroot}%{_metainfodir}/bid.mordulab.DesktopWaechter.metainfo.xml

%check
python3 tests/test_regeln.py
appstream-util validate-relax --nonet %{buildroot}%{_metainfodir}/bid.mordulab.DesktopWaechter.metainfo.xml

%files
%license LICENSE packaging/LICENSE.computer-use-linux computer-use-linux-%{cul_version}/LICENSES.crates
%doc README.md README.de.md
%{_bindir}/desktop-waechter
%{_datadir}/%{name}/
%{_libexecdir}/%{name}/
%{_datadir}/applications/bid.mordulab.DesktopWaechter.desktop
%{_metainfodir}/bid.mordulab.DesktopWaechter.metainfo.xml
%{_datadir}/icons/hicolor/scalable/apps/bid.mordulab.DesktopWaechter.svg
%{_datadir}/gnome-shell/extensions/%{uuid}/
%{_datadir}/gnome-shell/extensions/%{cul_uuid}/

%changelog
* Sat Dec 26 2026 mordu <https://wiki.mordulab.bid> - 0.3.0-1
- Warn before unknown apps and block apps by what they declare about themselves.
- Ask before switching to another workspace and return afterwards.
- Never click windows that cover the approved one, and cover them in images.
- Press buttons directly instead of by position. Read elements of Flatpak apps.

* Sat Dec 26 2026 mordu <https://wiki.mordulab.bid> - 0.2.4-1
- Add an application icon.

* Thu Dec 24 2026 mordu <https://wiki.mordulab.bid> - 0.2.3-1
- First public release.
