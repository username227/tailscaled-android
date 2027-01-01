{
  description = "Tailscale daemon Magisk module";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs";

  outputs = { self, nixpkgs }:
    let
      system = "aarch64-linux";
      pkgs = nixpkgs.legacyPackages.${system};

      tailscaled = pkgs.pkgsStatic.tailscale.overrideAttrs (prev: {
        name = "tailscaled-android";
        outputs = (prev.outputs or [ "out" ]) ++ [ "magiskTests" ];
        patches = (prev.patches or [ ]) ++ [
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
        ];
        patchFlags = [ "-p1" "--fuzz=0" ];
        # Apply only to the main build's copied vendor tree, preserving vendorHash.
        postConfigure = (prev.postConfigure or "") + ''
          chmod u+w vendor/github.com/tailscale/netlink/nl
          chmod u+w vendor/github.com/tailscale/netlink/nl/nl_linux.go
          patch -d vendor/github.com/tailscale/netlink -p1 --fuzz=0 < ${./patches/vendor-netlink-001-dump-safety.patch}
          patch -d vendor/github.com/tailscale/netlink -p1 --fuzz=0 < ${./patches/vendor-netlink-002-routing-deadlines.patch}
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
          go test -count=1 -run '^TestMagiskNetlink' github.com/tailscale/netlink/nl
          go test -count=1 -run '^TestMagiskAndroid' ./util/osuser ./ssh/tailssh
          go test -count=1 -run '^(TestAddAndDelConnmarkSaveRule|TestMagiskFirewallMarks|TestMagiskFirewallAndroidPolicy|TestMagiskRejectNFTables|TestMagiskNFTablesCleanupDisabled)$' ./util/linuxfw
          go test -count=1 -v -run '^TestMagiskFirewallConstructorFailure$' ./util/linuxfw
          go test -count=1 -run '^TestMagiskPolicy' ./wgengine/router/osrouter
          go test -count=1 -v -run '^TestMagiskFirewallInitLifecycle$' ./wgengine/router/osrouter
          go test -count=1 -run '^TestMagiskPaths$' ./paths
          go test -count=1 ./util/osuser
          go test -count=1 -run '^(TestMatchRule|TestEvalSSHPolicy|TestAcceptEnvPair|TestPathFromPAMEnvLine|TestExpandDefaultPathTmpl|TestIsRootUser|TestMergeForwardedEnv|TestForwardedEnvSecretNotOnArgv|TestIncubatorEnvServerOnly|TestForwardedEnvFileRoundTrip|TestParseIncubatorArgsEnvFD|TestLoadForwardedEnvLegacyEncodedEnv|TestLoadForwardedEnvSanitizesPairs|TestRootExecEnvExcludesClientEnv|TestDirectExecRootFallbackRefused)$' ./ssh/tailssh
          go test -count=1 -run '^(TestAddAndDeleteChains|TestAddAndDeleteHooks|TestAddAndDeleteBase|TestAddAndDelLoopbackRule|TestAddAndDelSNATRule|TestEnsureSNATForDst_ipt|TestAddAndDelCGNATRules|TestDelLoopbackRuleMissing)$' ./util/linuxfw
          go test -count=1 -run '^(TestBusyboxParseVersion|TestCIDRDiff|TestUpdateMagicsockPortChange|TestGetV6AvailableNilNFR|TestOrphanedAddrs)$' ./wgengine/router/osrouter
          go test -count=1 -run '^(TestRouterStates|TestRuleDeletedEvent|TestAddRemoveRules|TestSetSkipsNetfilterAddonsWhenSetupFails|TestSetRemovesOrphanedTailscaleAddrs|TestSetRemovesOrphanWithNetfilter|TestSetInstallsLoopbackRuleForExistingAddr|TestSetOrphanScanGatedByAddrChange|TestSetOrphanScanNotRetriedOnDuplicateLocalAddrs|TestSetKeepsNonTailscaleAddrs|TestSetSkipsV6OrphansWhenV6Unavailable|TestSetSkipsV6WhenInterfaceV6Unusable|TestSetSnapshotsV6Usable|TestCleanUpRemovesAllTailscaleAddrs|TestCleanUpRemovesV6OrphanWithoutNetfilter|TestCleanUpKeepsNearRangeAddrs|TestCleanUpOnlyTouchesTunInterface)$' ./wgengine/router/osrouter
          go test -count=1 -run '^TestMagiskStorage' ./cmd/tailscaled
          go test -count=1 -v -timeout=2m -run '^TestMagiskLifecycle' ./cmd/tailscaled ./wgengine/router/osrouter
          go test -count=1 -run '^TestMagiskSocketOverride$' ./cmd/tailscale/cli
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
          go test -count=1 -run '^(TestMagiskSocketMark|TestMagiskNetworkSocketControl|TestSocketMarkWorks)$' ./net/netns
          go test -count=1 -run '^(TestMagiskPolicyRouteRequest|TestMagiskPolicyRouteResult|TestMagiskPolicyRouteChange|TestMagiskPolicyRuleNotifications|TestMagiskPolicyRuleWire|TestIgnoreDuplicateNEWADDR|TestGoogleCloudRunDefaultRouteInterface|TestExtremelyLongProcNetRoute|TestAwsAppRunnerDefaultRouteInterface)$' ./net/netmon
          go test -count=1 -run '^TestMagiskDNS' ./net/androiddns ./net/dns ./net/dns/resolver
          go test -count=1 -timeout=2m ./feature/androiddns
          go test -count=1 -run '^TestMagiskCA' ./feature/androidbin
          go test -count=1 -run '^TestMagiskLocalAPI' ./ipn/ipnserver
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
        nativeBuildInputs = [ pkgs.zip ];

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
          find . -type f -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
          find . -type f | LC_ALL=C sort | \
            TZ=UTC zip -X -q -@ $out/tailscaled-magisk-$version.zip
        '';
      };
    in
    {
      packages.${system} = {
        inherit tailscaled iptables rsync;
        default = module;
      };
    };
}
