import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

function makeViewer() {
    const root = document.createElement("div");
    const box = root.attachShadow({mode:"open"});
    box.innerHTML = `
    <style>
    *{box-sizing:border-box}
    :host{display:block;width:100%;height:100%;min-height:180px;color:#ebf2f7;font:13px system-ui}
    section{height:100%;display:flex;flex-direction:column;background:#10151c;border:1px solid #35404b;border-radius:10px;overflow:hidden}
    nav,footer{display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:7px;background:#1a222d}
    button,select,a{border:1px solid #425366;border-radius:6px;background:#233041;padding:5px 8px;color:inherit;cursor:pointer;font:inherit;text-decoration:none}
    button:hover,button[aria-pressed=true],a:hover{background:#23556d;border-color:#76d6ff}
    button:focus-visible,canvas:focus-visible{outline:2px solid #76d6ff;outline-offset:-2px}
    .area{position:relative;flex:1;min-height:80px}
    canvas{position:absolute;inset:0;width:100%;height:100%;touch-action:none;cursor:ew-resize}
    span{margin-right:auto;color:#c5d6e6}input{width:88px;accent-color:#76d6ff}
    </style>
    <section>
      <nav><select aria-label="Comparison mode"><option>Wipe</option><option>Side by side</option><option>Enhanced</option><option>Original</option></select>
      <button id="swap">Swap sides</button><button id="reset">Fit</button>
      <input id="zoom" type="range" min="1" max="4" value="1" step=".05" aria-label="Zoom">
      <span id="factor">1×</span><button id="pop">Open window</button></nav>
      <div class="area"><canvas tabindex="0" aria-label="Drag to compare. Arrow keys move the divider. Shift drag to pan."></canvas></div>
      <footer><button id="prev" aria-label="Previous image">‹</button><span id="info">Queue an image</span>
      <button id="next" aria-label="Next image">›</button><a hidden target="_blank" rel="noopener">Open enhanced ↗</a></footer>
    </section>`;
    const cache=new Map();
    const q=s=>{if(!cache.has(s))cache.set(s,box.querySelector(s));return cache.get(s);};
    const canvas=q("canvas"), ctx=canvas.getContext("2d");
    let imgs=[], pairs=[], idx=0, split=.5, swapped=false, dx=0, dy=0, token=0, drag=null, dialog;
    const mode=q("select"), zoom=q("#zoom");
    function paint() {
        const w=canvas.clientWidth,h=canvas.clientHeight;
        if(!w||!h) return;
        const d=Math.min(devicePixelRatio||1,2);
        canvas.width=Math.round(w*d); canvas.height=Math.round(h*d);
        ctx.scale(d,d);
        ctx.fillStyle="#10151c";ctx.fillRect(0,0,w,h);
        if(!imgs.length) return;
        const side=mode.selectedIndex===1, x=w*split;
        function panel(k,start,end) {
            const im=imgs[k], area=side?end-start:w, mid=side?(start+end)/2:w/2;
            const scale=Math.min(area/im.width,h/im.height)*Number(zoom.value);
            const iw=im.width*scale,ih=im.height*scale;
            ctx.save();ctx.beginPath();ctx.rect(start,0,end-start,h);ctx.clip();
            ctx.drawImage(im,mid-iw/2+dx,h/2-ih/2+dy,iw,ih);
            const title=k?"NR":"Original";
            ctx.font="bold 12px system-ui";ctx.fillStyle="#0a101bd9";
            const left=start===0?10:w-ctx.measureText(title).width-30;
            ctx.fillRect(left,10,ctx.measureText(title).width+18,24);
            ctx.fillStyle=k?"#8ae2ff":"#fff";ctx.fillText(title,left+9,27);ctx.restore();
        }
        if(mode.selectedIndex>=2) panel(mode.selectedIndex===2?1:0,0,w);
        else {
            const cut=side?w/2:x;
            panel(+swapped,0,cut);panel(+!swapped,cut,w);
            ctx.fillStyle="#98eaff";ctx.fillRect(cut-1,0,2,h);
            if(!side) {
                ctx.beginPath();ctx.arc(cut,h/2,14,0,Math.PI*2);ctx.fill();
                ctx.fillStyle="#102536";ctx.font="bold 16px system-ui";ctx.fillText("‹ ›",cut-8,h/2+5);
            }
        }
        canvas.style.cursor=mode.selectedIndex===0?"ew-resize":"grab";
    }
    function load(i) {
        if(!pairs.length) return;
        idx=(i+pairs.length)%pairs.length;
        const id=++token;
        imgs=[];paint();q("a").hidden=true;q("#info").textContent="Loading…";
        Promise.all(pairs[idx].map(file=>new Promise((resolve,reject)=>{
            const im=new Image();
            im.onload=()=>resolve(im);im.onerror=reject;
            im.src=api.apiURL("/view?"+new URLSearchParams({filename:file.filename,subfolder:file.subfolder||"",type:file.type}));
        }))).then(images=>{
            if(token!==id) return;
            imgs=images;paint();
            q("#info").textContent=`${idx+1} / ${pairs.length} · ${imgs[1].width} × ${imgs[1].height} · ${pairs[idx][1].type==="output"?"Saved":"Preview only"}`;
            q("a").href=imgs[1].src;q("a").hidden=false;
        }).catch(()=>{if(id===token) q("#info").textContent="Preview unavailable. Queue again.";});
    }
    q("#prev").onclick=()=>load(idx-1);q("#next").onclick=()=>load(idx+1);
    q("#swap").onclick=()=>{swapped=!swapped;q("#swap").setAttribute("aria-pressed",String(swapped));paint();};
    function fit(){zoom.value=1;dx=dy=0;split=.5;zoom.oninput();}
    zoom.oninput=()=>{q("#factor").textContent=Number(zoom.value).toFixed(2)+"×";paint();};
    q("#reset").onclick=fit;mode.onchange=fit;
    const clamp=n=>Math.min(1,Math.max(0,n));
    canvas.onpointerdown=e=>{
        canvas.setPointerCapture(e.pointerId);
        drag={x:e.clientX,y:e.clientY,pan:e.shiftKey||mode.selectedIndex!==0};
        canvas.onpointermove(e);
    };
    canvas.onpointermove=e=>{
        if(!drag) return;
        const r=canvas.getBoundingClientRect();
        if(drag.pan) {
            dx+=(e.clientX-drag.x)*canvas.clientWidth/r.width;
            dy+=(e.clientY-drag.y)*canvas.clientHeight/r.height;
            drag.x=e.clientX;drag.y=e.clientY;
        } else split=clamp((e.clientX-r.left)/r.width);
        paint();
    };
    canvas.onlostpointercapture=canvas.onpointercancel=canvas.onpointerup=()=>{drag=null;};
    canvas.onkeydown=e=>{
        if(["ArrowLeft","ArrowRight","[","]"].includes(e.key)){
            e.preventDefault();e.stopPropagation();
            split=clamp(split+(["ArrowLeft","["].includes(e.key)?-.01:.01));paint();
        }
    };
    const observer=new ResizeObserver(paint);observer.observe(canvas);
    const section=q("section");
    ["a","#info","#factor","#pop","#swap","style"].forEach(q);
    function close(){
        if(!dialog)return;
        box.append(section);dialog.remove();dialog=null;q("#pop").textContent="Open window";paint();
    }
    q("#pop").onclick=()=>{
        if(dialog){close();return;}
        dialog=document.createElement("dialog");
        dialog.style.cssText="width:95vw;height:93vh;max-width:none;max-height:none;padding:0;border:0;background:#10151c;color:white;border-radius:12px";
        const host=document.createElement("div");dialog.append(host);
        const shadow=host.attachShadow({mode:"open"});
        shadow.append(q("style").cloneNode(true),section);
        document.body.append(dialog);dialog.oncancel=e=>{e.preventDefault();close();};
        dialog.showModal();q("#pop").textContent="Close";canvas.focus();paint();
    };
    // Controls move into the expanded view. Keep stable references in either shadow tree.
    return {root, update(data){
        if(!data?.nr_before?.length||data.nr_after?.length!==data.nr_before.length)return;
        pairs=data.nr_before.map((f,i)=>[f,data.nr_after[i]]);load(0);
    },destroy(){++token;observer.disconnect();close();}};
}

app.registerExtension({
    name:"iceM0nger.DLSS5NR.Compare",
    beforeRegisterNodeDef(type,def){
        if(def.name!=="IceNRCompare")return;
        const proto=type.prototype, created=proto.onNodeCreated, ran=proto.onExecuted, removed=proto.onRemoved;
        proto.onNodeCreated=function(...args){
            const result=created?.apply(this,args);
            const viewer=this.nrViewer=makeViewer();
            const widget=this.addDOMWidget("nr_view","NR_VIEW",viewer.root,{serialize:false,hideOnZoom:false});
            widget.computeSize=width=>[width,Math.max(260,width*.66)];
            this.setSize([600,540]);return result;
        };
        proto.onExecuted=function(data){ran?.apply(this,arguments);this.nrViewer?.update(data);};
        proto.onRemoved=function(...args){this.nrViewer?.destroy();return removed?.apply(this,args);};
    }
});
