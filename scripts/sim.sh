#!/usr/bin/env bash
# Build and run the simulator in sim/ with the Unreal Engine installed on this computer.
#
#   scripts/sim.sh build
#   scripts/sim.sh run [-RenderOffscreen] [other Unreal flags]
#
# `kit sim` starts it this way itself, and it quits if no `kit sim` is waiting for it.
#
# UNREAL_ENGINE names the engine folder if it is not in the usual place.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
project="$here/sim/PerceptionSim.uproject"
case "$(uname -s)" in
    Darwin) engine="${UNREAL_ENGINE:-/Users/Shared/Epic Games/UE_5.8}"; os=Mac
            editor="$engine/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" ;;
    Linux)  engine="${UNREAL_ENGINE:?set UNREAL_ENGINE to the engine folder}"; os=Linux
            editor="$engine/Engine/Binaries/Linux/UnrealEditor" ;;
    *) echo "On Windows, open sim/PerceptionSim.uproject in the editor."; exit 1 ;;
esac
# A Cesium ion token, for tilesets that come from ion, is read from here if not already set.
case "${1:-}" in
    build) "$engine/Engine/Build/BatchFiles/$os/Build.sh" PerceptionSimEditor "$os" Development -project="$project" ;;
    run)   shift
           exec "$editor" "$project" -game -windowed -ResX=1008 -ResY=672 -nosplash -unattended -nosound "$@" ;;
    *) sed -n 2,7p "$0"; exit 1 ;;
esac
