{
  description = "Tailscale daemon Magisk module";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs";

  outputs = { self, nixpkgs }:
    let
      system = "aarch64-linux";
      pkgs = nixpkgs.legacyPackages.${system};

      # Independent upstream content pin; Nixpkgs supplies the toolchain
      # and utilities, not the Tailscale release, source or vendor hashes.
      upstreamPin = builtins.fromJSON (builtins.readFile ./upstream/tailscale.json);
      basePatches = map (p: pkgs.fetchpatch2 {
        url = "https://github.com/tailscale/tailscale/commit/${p.commit}.patch?full_index=1";
        inherit (p) hash;
      }) upstreamPin.basePatches;
      strictPatchFlags = [ "-p1" "--fuzz=0" "--forward" ];
      projectPatches = [
        ./patches/0001-linuxfw-relocate-fwmark-bits-for-netd.patch
        ./patches/0002-router-single-inverted-fwmark-ip-rule.patch
        ./patches/0003-paths-magisk-module-layout.patch
        ./patches/0004-osuser-hardcode-root-user.patch
        ./patches/0005-tailssh-default-path-from-init-environ.patch
        ./patches/0006-dns-noop-os-configurator-on-android.patch
        ./patches/0007-router-lifecycle-regression.patch
        ./patches/0008-netns-preserve-socket-marks.patch
        ./patches/0009-magisk-dynamic-network-selection.patch
        ./patches/0010-magisk-android-dns-proxy.patch
        ./patches/0011-iptables-only-locking.patch
        ./patches/0012-root-only-localapi.patch
        ./patches/0013-firewall-initialization-safety.patch
        ./patches/0014-magisk-daemon-lifecycle.patch
        ./patches/0015-reuse-upstream-android-dns-and-ca.patch
        ./patches/0016-magisk-firewall-routing-recovery.patch
        ./patches/0017-magisk-ssh-localapi-security.patch
        ./patches/0018-magisk-android-hostinfo.patch
        ./patches/0019-magisk-ipv6-filter-probe.patch
        ./patches/0020-magisk-missing-hook-target.patch
      ];
      vendorNetlinkPatches = [
        ./patches/vendor-netlink-001-dump-safety.patch
        ./patches/vendor-netlink-002-routing-deadlines.patch
      ];

      tailscaled = pkgs.pkgsStatic.tailscale.overrideAttrs (prev: {
        name = "tailscaled-android";
        version = upstreamPin.version;
        src = pkgs.fetchFromGitHub {
          owner = "tailscale";
          repo = "tailscale";
          rev = upstreamPin.commit;
          hash = upstreamPin.sourceHash;
        };
        vendorHash = upstreamPin.vendorHash;
        outputs = (prev.outputs or [ "out" ]) ++ [ "magiskTests" ];
        patches = basePatches ++ projectPatches;
        patchFlags = strictPatchFlags;
        # Apply only to the main build's copied vendor tree, preserving vendorHash.
        postConfigure = (prev.postConfigure or "") + ''
          chmod u+w vendor/github.com/tailscale/netlink/nl
          chmod u+w vendor/github.com/tailscale/netlink/nl/nl_linux.go
          ${pkgs.lib.concatMapStringsSep "\n" (p: "patch -d vendor/github.com/tailscale/netlink ${pkgs.lib.escapeShellArgs strictPatchFlags} < ${p}") vendorNetlinkPatches}
        '';
        # Nixpkgs disables the full upstream suite; make our targeted
        # security regression tests mandatory for this module build.
        doCheck = true;
        nativeCheckInputs = (prev.nativeCheckInputs or [ ]) ++ [
          pkgs.coreutils
          pkgs.getent
        ];
        checkPhase = ''
          runHook preCheck
          # Always run every fork-specific test in these packages, not a
          # fragile list of individual test names. Keep upstream regressions below.
          go test -p 1 -count=1 -v -timeout=3m -run '^TestMagisk' \
            github.com/tailscale/netlink/nl \
            ./util/osuser ./ssh/tailssh ./util/linuxfw \
            ./wgengine/router/osrouter ./paths ./cmd/tailscaled \
            ./cmd/tailscale/cli ./net/netns ./net/netmon \
            ./net/androiddns ./net/dns ./net/dns/resolver \
            ./feature/androiddns ./feature/androidbin ./ipn/ipnserver ./hostinfo
          go test -count=1 ./util/osuser
          go test -count=1 -run '^TestAddAndDelConnmarkSaveRule$' ./util/linuxfw
          go test -count=1 -run '^(TestMatchRule|TestEvalSSHPolicy|TestAcceptEnvPair|TestPathFromPAMEnvLine|TestExpandDefaultPathTmpl|TestIsRootUser|TestMergeForwardedEnv|TestForwardedEnvSecretNotOnArgv|TestIncubatorEnvServerOnly|TestForwardedEnvFileRoundTrip|TestParseIncubatorArgsGroups|TestParseIncubatorArgsEnvFD|TestLoadForwardedEnvLegacyEncodedEnv|TestLoadForwardedEnvSanitizesPairs|TestRootExecEnvExcludesClientEnv|TestDirectExecRootFallbackRefused)$' ./ssh/tailssh
          go test -count=1 -run '^(TestAddAndDeleteChains|TestAddAndDeleteHooks|TestAddAndDeleteBase|TestAddAndDelLoopbackRule|TestAddAndDelSNATRule|TestEnsureSNATForDst_ipt|TestAddAndDelCGNATRules|TestDelLoopbackRuleMissing|TestNewIPTablesRunnerIP6TablesInitFailure)$' ./util/linuxfw
          go test -count=1 -run '^(TestBusyboxParseVersion|TestCIDRDiff|TestUpdateMagicsockPortChange|TestGetV6AvailableNilNFR|TestOrphanedAddrs)$' ./wgengine/router/osrouter
          go test -count=1 -run '^(TestRouterStates|TestRuleDeletedEvent|TestAddRemoveRules|TestSetSkipsNetfilterAddonsWhenSetupFails|TestSetRemovesOrphanedTailscaleAddrs|TestSetRemovesOrphanWithNetfilter|TestSetInstallsLoopbackRuleForExistingAddr|TestSetOrphanScanGatedByAddrChange|TestSetOrphanScanNotRetriedOnDuplicateLocalAddrs|TestSetKeepsNonTailscaleAddrs|TestSetSkipsV6OrphansWhenV6Unavailable|TestSetSkipsV6WhenInterfaceV6Unusable|TestSetSnapshotsV6Usable|TestCleanUpRemovesAllTailscaleAddrs|TestCleanUpRemovesV6OrphanWithoutNetfilter|TestCleanUpKeepsNearRangeAddrs|TestCleanUpOnlyTouchesTunInterface)$' ./wgengine/router/osrouter
          # Linux integration sessions otherwise use FHS paths absent in Nix.
          # Supply a usable shell only for the current sandbox account.
          # Preserve real getent behavior for every other account/database.
          realGetent="$(command -v getent)"
          testShell="$(command -v bash)"
          testUser="$(id -un)"
          testUID="$(id -u)"
          mkdir -p "$TMPDIR/ssh-test-bin"
          cat > "$TMPDIR/ssh-test-bin/getent" <<EOF
          #!$testShell
          set -o pipefail
          "$realGetent" "\$@" | ${pkgs.gawk}/bin/awk -F: -v OFS=: -v user="$testUser" -v uid="$testUID" -v shell="$testShell" '
            NF == 7 && \$1 == user && \$3 == uid && \$7 == "/noshell" { \$7 = shell }
            { print }
          '
          EOF
          chmod 0755 "$TMPDIR/ssh-test-bin/getent"
          export PATH="$TMPDIR/ssh-test-bin:$PATH"
          export TAILSCALE_SSH_DEFAULT_PATH="$PATH"
          test "$(getent passwd "$testUser" | cut -d: -f7)" = "$testShell"
          command -v sleep
          command -v getent
          go test -count=1 -timeout=5m -run '^(TestSSHAuthFlow|TestSSHRecordingCancelsSessionsOnUploadFailure|TestMultipleRecorders|TestSSHRecordingNonInteractive|TestSSHSFTPRecording)$' ./ssh/tailssh
          go test -count=1 -run '^TestSocketMarkWorks$' ./net/netns
          go test -count=1 -run '^(TestIgnoreDuplicateNEWADDR|TestGoogleCloudRunDefaultRouteInterface|TestExtremelyLongProcNetRoute|TestAwsAppRunnerDefaultRouteInterface)$' ./net/netmon
          go test -count=1 -timeout=2m ./feature/androiddns
          # Keep privileged test executables out of the shipped daemon/module.
          mkdir -p "$magiskTests"
          go test -c -o "$magiskTests/ipnserver.test" ./ipn/ipnserver
          runHook postCheck
        '';
        nativeBuildInputs = prev.nativeBuildInputs ++ [ pkgs.nukeReferences ];
        postInstall = "wrapProgram() { return; };" + prev.postInstall;
        postFixup = (prev.postFixup or "") + ''
          nuke-refs $out/bin/tailscaled
        '';
      });

      # Realize the exact build inputs, not independently downloaded versions
      # or a second hand-maintained patch list. Source and vendor manifests are
      # separate so a source conflict is reported before Go vendoring starts.
      patchManifest = stage: source: patches: pkgs.writeText "tailscale-${stage}-patch-inputs.json" (
        builtins.toJSON {
          inherit stage source patches;
          version = tailscaled.version;
          upstream = upstreamPin;
          flags = strictPatchFlags;
          nixpkgsRev = (builtins.fromJSON (builtins.readFile ./flake.lock)).nodes.nixpkgs.locked.rev;
        }
      );
      patchSourceManifest = patchManifest "source" tailscaled.src tailscaled.patches;
      patchVendorManifest = patchManifest "vendor-netlink" "${tailscaled.goModules}/github.com/tailscale/netlink" vendorNetlinkPatches;

      iptables = pkgs.pkgsStatic.iptables.overrideAttrs (prev: {
        configureFlags = (prev.configureFlags or [ ]) ++ [
          "--with-xt-lock-name=/system/etc/xtables.lock"
        ];
      });

      rsync = pkgs.pkgsStatic.rsync.overrideAttrs (prev: {
        doCheck = false;
        configureFlags = prev.configureFlags ++ [ "--disable-idn" ];
        nativeBuildInputs = prev.nativeBuildInputs ++ [ pkgs.nukeReferences ];
        postFixup = (prev.postFixup or "") + ''
          nuke-refs $out/bin/rsync
        '';
      });

      module = pkgs.stdenvNoCC.mkDerivation {
        pname = "tailscaled-magisk";
        version = tailscaled.version;
        src = ./module;
        nativeBuildInputs = [ pkgs.zip pkgs.python3 ];

        unpackPhase = ''
          cp -r $src source
          chmod +w source
          cd source
        '';

        doCheck = true;
        checkPhase = ''
          runHook preCheck
          sh ${./tests/lifecycle-scripts.sh} .
          sh ${./tests/selinux-policy.sh} .
          runHook postCheck
        '';

        configurePhase = ''
          substituteInPlace module.prop \
            --subst-var version
        '';

        buildPhase = ''
          install -Dm755 -t system/product/bin \
            ${tailscaled}/bin/tailscaled \
            ${iptables}/bin/xtables-legacy-multi \
            ${rsync}/bin/rsync
        '';

        installPhase = ''
          mkdir $out
          # Preserve executable installer/service entry points in the ZIP.
          chmod 0755 META-INF/com/google/android/update-binary service.sh uninstall.sh
          find . -type f -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
          find . -type f | LC_ALL=C sort | \
            TZ=UTC zip -X -q -@ $out/tailscaled-magisk-$version.zip
          # Validate the produced archive for every module build, not only CI.
          python3 ${./tests/package-validation.py} "$out/tailscaled-magisk-$version.zip" ${./module} --expected-version ${upstreamPin.version}
        '';
      };
      patchInventory = builtins.filter (name: pkgs.lib.hasSuffix ".patch" name)
        (builtins.attrNames (builtins.readDir ./patches));
    in
    assert upstreamPin.schema == 1 && upstreamPin.repository == "tailscale/tailscale";
    assert builtins.match "[1-9][0-9]*[.][0-9]*[02468][.][0-9]+" upstreamPin.version != null;
    assert upstreamPin.tag == "v${upstreamPin.version}" && builtins.match "[0-9a-f]{40}" upstreamPin.commit != null;
    assert pkgs.lib.sort builtins.lessThan (map builtins.baseNameOf (projectPatches ++ vendorNetlinkPatches)) == patchInventory;
    {
      packages.${system} = {
        inherit tailscaled iptables rsync patchSourceManifest patchVendorManifest;
        # Test-only: real static shell/applets for the isolated hook fixture.
        magiskTestShell = pkgs.pkgsStatic.busybox;
        default = module;
      };
    };
}
