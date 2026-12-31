{
  description = "Tailscale daemon Magisk module";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs";

  outputs = { self, nixpkgs }:
    let
      system = "aarch64-linux";
      pkgs = nixpkgs.legacyPackages.${system};

      tailscaled = pkgs.pkgsStatic.tailscale.overrideAttrs (prev: {
        name = "tailscaled-android";
        patches = (prev.patches or [ ]) ++ [
          ./patches/0001-linuxfw-relocate-fwmark-bits-for-netd.patch
          ./patches/0002-router-single-inverted-fwmark-ip-rule.patch
          ./patches/0003-paths-magisk-module-layout.patch
          ./patches/0004-osuser-hardcode-root-user.patch
          ./patches/0005-tailssh-default-path-from-init-environ.patch
          ./patches/0006-dns-noop-os-configurator-on-android.patch
        ];
        patchFlags = [ "-p1" "--fuzz=0" ];
        # Nixpkgs disables the full upstream suite; make our targeted
        # security regression tests mandatory for this module build.
        doCheck = true;
        nativeCheckInputs = (prev.nativeCheckInputs or [ ]) ++ [
          pkgs.coreutils
          pkgs.getent
        ];
        checkPhase = ''
          runHook preCheck
          go test -count=1 -run '^TestMagiskAndroid' ./util/osuser ./ssh/tailssh
          go test -count=1 -run '^(TestAddAndDelConnmarkSaveRule|TestMagiskFirewallMarks|TestMagiskRejectNFTables)$' ./util/linuxfw
          go test -count=1 -run '^TestMagiskPolicy' ./wgengine/router/osrouter
          go test -count=1 -run '^TestMagiskPaths$' ./paths
          go test -count=1 ./util/osuser
          go test -count=1 -run '^(TestMatchRule|TestEvalSSHPolicy|TestAcceptEnvPair|TestPathFromPAMEnvLine|TestExpandDefaultPathTmpl|TestIsRootUser|TestMergeForwardedEnv|TestForwardedEnvSecretNotOnArgv|TestIncubatorEnvServerOnly|TestForwardedEnvFileRoundTrip|TestParseIncubatorArgsEnvFD|TestLoadForwardedEnvLegacyEncodedEnv|TestLoadForwardedEnvSanitizesPairs|TestRootExecEnvExcludesClientEnv|TestDirectExecRootFallbackRefused)$' ./ssh/tailssh
          go test -count=1 -run '^(TestAddAndDeleteChains|TestAddAndDeleteHooks|TestAddAndDeleteBase|TestAddAndDelLoopbackRule|TestAddAndDelSNATRule|TestEnsureSNATForDst_ipt|TestAddAndDelCGNATRules|TestDelLoopbackRuleMissing)$' ./util/linuxfw
          go test -count=1 -run '^(TestBusyboxParseVersion|TestCIDRDiff|TestUpdateMagicsockPortChange|TestGetV6AvailableNilNFR|TestOrphanedAddrs)$' ./wgengine/router/osrouter
          # Linux integration sessions otherwise use FHS paths absent in Nix.
          export TAILSCALE_SSH_DEFAULT_PATH="$PATH"
          command -v sleep
          command -v getent
          go test -count=1 -timeout=5m -run '^(TestSSHAuthFlow|TestSSHRecordingCancelsSessionsOnUploadFailure|TestMultipleRecorders|TestSSHRecordingNonInteractive|TestSSHSFTPRecording)$' ./ssh/tailssh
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
          "--with-xt-lock-name=/data/adb/tailscale/xtables.lock"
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
