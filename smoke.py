"""Offline .NET 10 rehearsal. Only runs the built-in toy code in disposable containers."""
import argparse
import os
import subprocess
import uuid

IMAGE = "mcr.microsoft.com/dotnet/sdk:10.0"
PROJECT = """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net10.0</TargetFramework>
    <NuGetAudit>false</NuGetAudit>
  </PropertyGroup>
</Project>"""

# Requirement: a parcel weighing exactly 20 kg is accepted. Anything heavier is rejected.
CASES = (
    ("baseline", "kg < 20", (19, 21), "OK"),
    ("unchanged", "kg < 20", (19, 20, 21), "FAIL 20"),
    ("overbroad", "true", (19, 20, 21), "FAIL 21"),
    ("reference", "kg <= 20", (19, 20, 21), "OK"),
)


def script(rule, weights):
    assertions = "\n".join(
        f'if (Accept({w}) != {str(w <= 20).lower()}) '
        f'{{ System.Console.WriteLine("FAIL {w}"); return 1; }}' for w in weights
    )
    return f"""set -eu
fail() {{
    echo "Isolation check failed: $1" >&2
    exit 1
}}
test "$(id -u)" = 10001 || fail "expected UID 10001"
test ! -e /var/run/docker.sock || fail "Docker socket visible"
test -z "${{TRIAL_HOST_ONLY:-}}" || fail "host marker visible"
test "$(ls /sys/class/net)" = lo || fail "expected only loopback"
test ! -e /work/previous || fail "previous run marker visible"
test "$(awk '$2=="/" {{print substr($4,1,2)}}' /proc/mounts)" = ro || fail "expected read-only root"
touch /work/previous || fail "cannot write to /work"
cat > Toy.csproj <<'EOF'
{PROJECT}
EOF
cat > NuGet.Config <<'EOF'
<configuration><packageSources><clear /></packageSources></configuration>
EOF
cat > Program.cs <<'EOF'
static bool Accept(int kg) => {rule};
{assertions}
System.Console.WriteLine("OK");
return 0;
EOF
dotnet build Toy.csproj --nologo --disable-build-servers -v:q
echo CHECK
exec dotnet bin/Debug/net10.0/Toy.dll
"""


def run():
    image = subprocess.check_output(
        ["docker", "image", "inspect", "--format", "{{.Id}}", IMAGE], text=True, timeout=15
    ).strip()
    print(IMAGE, image, flush=True)
    for label, rule, weights, expected in CASES:
        name = "trial-" + uuid.uuid4().hex
        args = ["docker", "run", "--rm", "-i", "--name", name, "--pull=never",
                "--network=none", "--read-only", "--cap-drop=ALL",
                "--security-opt=no-new-privileges", "--user=10001:10001",
                "--cpus=2", "--memory=2g", "--pids-limit=256",
                "--tmpfs=/tmp:rw,size=256m,mode=1777",
                "--tmpfs=/work:rw,size=512m,uid=10001,gid=10001",
                "-w", "/work", "-e", "HOME=/work", "-e", "DOTNET_CLI_HOME=/work",
                "-e", "DOTNET_CLI_TELEMETRY_OPTOUT=1", "-e", "DOTNET_NOLOGO=1",
                "-e", "DOTNET_GENERATE_ASPNET_CERTIFICATE=false", image, "sh", "-s"]
        try:
            p = subprocess.run(args, input=script(rule, weights).encode(), timeout=90,
                               capture_output=True, env=dict(os.environ, TRIAL_HOST_ONLY="dummy"))
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            subprocess.run(["docker", "rm", "-f", name], timeout=15, check=False)
            raise
        output = p.stdout.decode(errors="replace").strip().splitlines()
        if p.returncode != int(expected != "OK") or output[-2:] != ["CHECK", expected]:
            raise SystemExit(f"{label}: unexpected exit {p.returncode}\n"
                             + "\n".join(output[-10:]) + "\n" + p.stderr.decode(errors="replace")[-1200:])
        print(f"{label}: {expected} (expected)", flush=True)
    print("4/4 controls matched. No model, agent or TRX verification involved.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="use the local Docker context and cached SDK image")
    if parser.parse_args().run:
        try:
            run()
        except (OSError, subprocess.SubprocessError) as exc:
            raise SystemExit(str(exc)) from exc
    else:
        parser.print_help()
