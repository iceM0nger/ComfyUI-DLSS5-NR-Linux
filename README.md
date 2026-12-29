# ComfyUI · DLSS 5 NR for Linux

> [!IMPORTANT]
> **Install [DLSS5VKLayer Enhanced for Linux](https://github.com/iceM0nger/DLSS5VKLayer-Enhanced/tree/enhanced#linux-install-from-the-repository) first.** The ComfyUI nodes require its `dlssnr_helper.exe` and a configured Proton environment. The node installer does not install Enhanced, Proton or NVIDIA binaries.
>
> **Tested with [Enhanced 0.8.2](https://github.com/iceM0nger/DLSS5VKLayer-Enhanced/tree/0.8.2-1) · Required protocol SHM v38.** [Set up the helper](#required-setup) before installing the nodes.

Compare a generated photograph with its neural rendering and save the enhanced pixels directly from ComfyUI. Inspired by watching images through MPV with **[DLSS5VKLayer Enhanced](https://github.com/iceM0nger/DLSS5VKLayer-Enhanced)** active.

![ComfyUI wipe viewer showing a yellow taxi with the original on the left and DLSS 5 NR on the right](docs/screenshots/dlss5-nr-taxi.jpg)

*Original on the left, NR on the right. Captured in ComfyUI on Linux with an RTX 5080.*

**0.1.0 alpha · Linux x86-64 · Proton · Enhanced 0.8.2 / SHM v38**

**The maintainer confirmed that neural rendering works in ComfyUI on an RTX 5080 running Linux.** The node processes still images individually, including images in a batch.

Automated tests use a simulated worker, CPU tensors and a simulated browser environment. We welcome reports on image quality and the comparison viewer across GPUs and browsers. Please include your driver, runner, helper version and resolution in reports. Remove sensitive paths and prompts from logs before posting.

## Example workflow

[Open DLSS5-NR.json on GitHub](https://github.com/iceM0nger/ComfyUI-DLSS5-NR-Linux/blob/main/examples/DLSS5-NR.json) · [Download the raw workflow](https://raw.githubusercontent.com/iceM0nger/ComfyUI-DLSS5-NR-Linux/main/examples/DLSS5-NR.json)

Save the raw JSON and drag it onto the ComfyUI canvas after installing the nodes. Choose your own photo in **Load Image**. The example sends the same photo to **Enhance** and to the original input of **Compare & Save**. Set **Preview Only** before queuing if you want to compare without writing the enhanced PNG.

## Required setup

ComfyUI sends image pixels directly to the Enhanced helper. You can leave MPV closed and Vulkan capture disabled for ComfyUI. If Enhanced already works with Proton under the account that runs ComfyUI, skip to [Install](#install).

1. On the Linux x86-64 machine running ComfyUI, follow the [Enhanced Linux installation guide](https://github.com/iceM0nger/DLSS5VKLayer-Enhanced/tree/enhanced#linux-install-from-the-repository). Use a working NVIDIA Vulkan driver and a helper that supports **SHM v38**.
2. As the same desktop user who runs ComfyUI, open `dlssnr-gui-gtk`. Select a **Proton** runner and import your licensed NVIDIA files through **Gear → NGX binaries**. The bridge checks for `nvngx_dlssnr.dll`.
3. Start Enhanced with Proton once to initialize its prefix. The node reads `$XDG_CONFIG_HOME/dlssnr/config.ini` (normally `~/.config/dlssnr/config.ini`) and uses `~/.local/share/dlssnr/prefix`.

## Install

1. Close ComfyUI. Run these commands as your desktop user. Change the final path if needed.

```bash
mkdir -p ~/.DEV/.github
cd ~/.DEV/.github
git clone https://github.com/iceM0nger/ComfyUI-DLSS5-NR-Linux.git
cd ComfyUI-DLSS5-NR-Linux
bash install.sh ~/mnt/ai/ComfyUI
```

2. Look for **NR evaluation confirmed**. Restart ComfyUI and refresh the browser. Under **Workflows → DLSS5 NR**, open **DLSS5-NR** and choose a photo in Load Image. Start around 1024 × 1024.

If setup fails, run `python3 smoke.py --check` from the node checkout to check the helper, runner, prefix and binary paths. Run `python3 smoke.py` for the actual GPU test. If you see **Unsupported NR helper protocol**, check the Enhanced version against the required SHM v38.

The installer links this checkout into custom_nodes, copies a sample workflow and runs a synthetic GPU check. It uses Python 3.10+ and your existing ComfyUI dependencies. It leaves existing files alone. If a folder named MiniMax H3 is present in the default user's workflows, the installer also creates local NR copies of compatible graphs with a single Save Image or Preview Image output. These copies keep your prompts and settings on your machine. Review graphs before sharing them. Saved PNGs follow ComfyUI's workflow metadata settings.

## Connect any image workflow

| From | To |
| --- | --- |
| Load Image, VAE Decode or final retouching node | **DLSS 5 NR • Enhance (Linux)** → image |
| Same original image | **DLSS 5 NR • Compare & Save** → original |
| Enhance → enhanced | Compare & Save → enhanced |

**Preview + Save** writes the complete enhanced batch under `output/DLSS5_NR/`. **Preview Only** creates temporary images. The comparison line, captions and zoom never appear in the saved PNGs. Original images used for comparison are written to ComfyUI's temporary folder. Only connected graphs are affected. To use your own output format, wire Enhance directly into a compatible save node.

### Inspect the result

- Drag the round divider in **Wipe** or focus the canvas and use **[** and **]**.
- Choose **Side by side**, **Original** or **Enhanced**. Swap sides, zoom to 4× and Shift-drag to pan. **Fit** recenters the view.
- **Open window** expands the viewer inside the browser. Escape closes it. Use the arrows below the image to step through a batch. No model rerun is needed for these controls.
- **Open enhanced** opens the full image. Comparison takes place after rendering, not during individual sampler steps.

### Tuning

Start with Natural, intensity 1, structure 1, skin −1 and blend 1. Skin −1 follows structure. Reduce blend to keep more of the source. A white mask applies the edit and black preserves the original. Supply one full-size mask or one per frame. Alpha is preserved.

## How it works

The bridge launches a fresh Proton helper per still, using a private sparse file under /tmp and the existing Enhanced prefix. It supplies SDR RGBA8 pixels and requires a matching response sequence, dimensions, model status and evaluation counter. The node raises an error if the helper fails. It never writes to the player's shared frame buffer. A separate process for each image avoids carrying temporal history into the next photo but adds startup time and GPU memory pressure. Close other VRAM-heavy applications when testing.

The initial version uses one NR pass, automatic masking and no motion vectors. It does not duplicate MPV's colour management, temporal processing, scaling or compositor. Output retains the original size. Frames are padded to at least 320 pixels and aligned to eight, with an upper limit of 7680 × 4320. No HDR, video or automatic tiling yet.

## Diagnostics

```bash
python3 smoke.py --check
python3 smoke.py
python3 tests/test_bridge.py
node tests/viewer.mjs
```

The first command checks local files only. The second runs the actual helper without a personal photo. For the ComfyUI CPU integration test, run `tests/comfy_cpu.py` with ComfyUI on PYTHONPATH and its Python environment active.

The bridge reads runner_path, runner_type and binaries from `~/.config/dlssnr/config.ini` (or XDG_CONFIG_HOME). It looks for the helper under `~/.local/lib/dlssnr/helper`, `/usr/lib/dlssnr/helper` or `/usr/lib64/dlssnr/helper`. It expects a working Proton prefix at `~/.local/share/dlssnr/prefix`. Use a matching v38 build. A different protocol requires a new layout check. Only use a trusted local configuration and runner.

To uninstall, remove the ComfyUI custom_nodes symlink and the NR workflow copies you no longer want. The original workflows, saved images and Enhanced installation are independent.

Independent community project. No NVIDIA affiliation or endorsement.
