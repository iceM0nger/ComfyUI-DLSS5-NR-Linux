#!/usr/bin/env bash
set -euo pipefail
project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
comfy=${1:-"$HOME/mnt/ai/ComfyUI"}
py=${COMFY_PYTHON:-python3}
[[ -f "$comfy/main.py" && -d "$comfy/custom_nodes" ]] || { echo "Pass the ComfyUI root as argument 1."; exit 1; }
target="$comfy/custom_nodes/ComfyUI-DLSS5-NR-Linux"
example="$comfy/user/default/workflows/DLSS5 NR"
"$py" -B "$project/smoke.py" --check
if [[ -e "$target" || -L "$target" ]]; then
    [[ "$target" -ef "$project" ]] || { echo "Existing node preserved at $target"; exit 1; }
else
    ln -sT -- "$project" "$target"
fi
mkdir -p "$example"
if [[ ! -e "$example/DLSS5-NR.json" && ! -L "$example/DLSS5-NR.json" ]]; then
    cp "$project/examples/DLSS5-NR.json" "$example/"
fi
"$py" -B "$project/workflow_copies.py" "$comfy/user/default/workflows"
echo "Installed at $target. Restart ComfyUI and load Workflows → DLSS5 NR → DLSS5-NR."
echo "Running an independent synthetic frame through your Proton helper."
"$py" -B "$project/smoke.py"
