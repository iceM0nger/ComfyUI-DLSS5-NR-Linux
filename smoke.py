"""Run from the checkout with Python 3.10+ on the Linux desktop."""
from bridge import launch_config, render
import sys

if __name__ == "__main__":
    cmd, _ = launch_config()
    print("Found helper:", cmd[-1], flush=True)
    if "--check" not in sys.argv:
        w, h = 768, 512
        sample = bytearray()
        for y in range(h):
            for x in range(w):
                sample.extend((x//3,y//2,40+160*((x//35+y//35)%2),255))
        out = render(bytes(sample), w, h)
        delta = sum(a!=b for i,(a,b) in enumerate(zip(sample,out)) if i%4!=3)
        if not delta:
            sys.exit("Helper answered, but RGB was identical. Check the NR installation.")
        print(f"NR evaluation confirmed at {w} × {h}. {delta:,} RGB channel values changed.")
