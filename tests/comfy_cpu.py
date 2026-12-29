"""Run with ComfyUI on PYTHONPATH. Uses real nodes and PNG writer, simulated NR."""
import asyncio,importlib.util,sys,tempfile
from pathlib import Path
from unittest.mock import patch
sys.argv=["main.py","--cpu"]
import comfy.options
comfy.options.enable_args_parsing()
import nodes,folder_paths,torch
from PIL import Image
root=Path(__file__).resolve().parents[1]
assert asyncio.run(nodes.load_custom_node(str(root)))
enhance=nodes.NODE_CLASS_MAPPINGS["IceNRLinux"]()
compare=nodes.NODE_CLASS_MAPPINGS["IceNRCompare"]()
def fake(data,w,h,**kwargs):
    assert (w,h)==(328,320)
    return bytes(255-b for b in data)
a=torch.zeros(2,240,321,4)
a[1,...,1]=1
a[...,3]=.75
mask=torch.ones((1,240,321))
mask[:,:,:10]=0
with patch.dict(enhance.run.__globals__,render=fake):
    b,=enhance.run(a,"Natural",1.,1.,-1.,1.,mask)
assert torch.equal(b[...,3],a[...,3]) and torch.equal(b[:,:,:10],a[:,:,:10])
assert b[0,12,30,1]==1 and b[1,12,30,1]==0
with tempfile.TemporaryDirectory() as d:
    out=Path(d)/'saved'
    folder_paths.set_output_directory(str(out))
    folder_paths.set_temp_directory(str(Path(d)/'temp'))
    data=compare.show(a,b,'Preview Only','NR/test')['ui']
    assert len(data['nr_before'])==len(data['nr_after'])==2 and not out.exists()
    data=compare.show(a,b,'Preview + Save','NR/test')['ui']
    files=sorted(out.rglob('*.png'))
    assert len(files)==2
    for i,f in enumerate(files):
        with Image.open(f) as im:
            assert im.size==(321,240) and im.getpixel((30,12))==(255,255-i*255,255,191)
    print("PASS: ComfyUI registration, batch mask, alpha, padding, preview only, clean saved PNGs")
