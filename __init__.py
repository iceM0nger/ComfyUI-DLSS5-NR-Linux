"""DLSS5 NR still images and independent before/after viewer for ComfyUI."""
from .bridge import STYLES, render

WEB_DIRECTORY = "./web"


class Enhance:
    CATEGORY = "image/DLSS5 NR"
    FUNCTION = "run"
    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("enhanced",)
    DESCRIPTION = "Linux NR still-image pass. Connect enhanced to NR Compare or Save Image."

    @classmethod
    def INPUT_TYPES(cls):
        control = lambda value, low=0.: ("FLOAT", {"default": value, "min": low, "max": 2., "step": .05})
        return {"required": {
            "image": ("IMAGE",), "style": (["Natural","Default","Cinematic"],),
            "intensity": control(1.), "structure": control(1.), "skin": control(-1., -1.),
            "blend": ("FLOAT", {"default": 1., "min": 0.01, "max": 1., "step": .01}),
        }, "optional": {"mask": ("MASK",)}}

    def run(self, image, style, intensity, structure, skin, blend, mask=None):
        import torch
        import numpy as np
        from comfy.model_management import throw_exception_if_processing_interrupted as cancel
        from comfy.utils import ProgressBar

        if image.ndim != 4 or image.shape[-1] not in (3,4) or not len(image):
            raise ValueError("Expected RGB or RGBA image batch")
        n, h, w, channels = image.shape
        if mask is not None and (mask.ndim != 3 or len(mask) not in (1,n) or tuple(mask.shape[1:]) != (h,w)):
            raise ValueError("Use a full-size mask, either one mask or one per frame.")
        out = torch.empty(image.shape, dtype=torch.float32, device="cpu")
        progress = ProgressBar(n)
        for i, frame in enumerate(image):
            cancel()
            original = frame.detach().cpu().float().clamp(0,1)
            rgb = original[..., :3]
            # Pad small portraits and align the input. Crop the helper answer back to the same size.
            pw, ph = max(320,(w+7)//8*8), max(320,(h+7)//8*8)
            if pw > 7680 or ph > 4320:
                raise ValueError("NR v38 limit is 7680 × 4320. Resize before enhancement.")
            px = np.full((ph,pw,4),255,dtype=np.uint8)
            px[:h,:w,:3] = (rgb*255).round().byte().numpy()
            px[h:] = px[h-1:h]
            px[:,w:] = px[:,w-1:w]
            raw = render(px.tobytes(),pw,ph,style=style,intensity=intensity,
                         structure=structure,skin=skin,cancel=cancel)
            result = torch.from_numpy(np.frombuffer(raw,np.uint8).reshape(ph,pw,4)[:h,:w,:3].copy()).float()/255
            amount = blend
            if mask is not None:
                amount = mask[i % len(mask)].detach().cpu().float().clamp(0,1).unsqueeze(-1)*blend
            out[i,...,:3] = torch.lerp(rgb,result,amount)
            if channels == 4:
                out[i,...,3] = original[...,3]
            progress.update(1)
        return (out,)


class Compare:
    CATEGORY = "image/DLSS5 NR"
    FUNCTION = "show"
    OUTPUT_NODE = True
    RETURN_TYPES = ()
    DESCRIPTION = "Wipe and side-by-side viewer. Saves only the clean enhanced batch by default."

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"original": ("IMAGE",), "enhanced": ("IMAGE",),
                "output": (["Preview + Save","Preview Only"],),
                "filename_prefix": ("STRING", {"default": "DLSS5_NR/Enhanced"})},
                "hidden": {"prompt": "PROMPT","extra_pnginfo":"EXTRA_PNGINFO"}}

    def show(self,original,enhanced,output,filename_prefix,prompt=None,extra_pnginfo=None):
        from nodes import SaveImage, PreviewImage
        if original.shape != enhanced.shape or not len(original):
            raise ValueError("Connect matching original and enhanced batches")
        before = PreviewImage().save_images(original,"NR_before")["ui"]["images"]
        if output == "Preview + Save":
            after = SaveImage().save_images(enhanced,filename_prefix,prompt,extra_pnginfo)["ui"]["images"]
        else:
            after = PreviewImage().save_images(enhanced,"NR_after")["ui"]["images"]
        return {"ui": {"nr_before":before,"nr_after":after}}


NODE_CLASS_MAPPINGS = {"IceNRLinux":Enhance,"IceNRCompare":Compare}
NODE_DISPLAY_NAME_MAPPINGS = {"IceNRLinux":"DLSS 5 NR • Enhance (Linux)",
                              "IceNRCompare":"DLSS 5 NR • Compare & Save"}
