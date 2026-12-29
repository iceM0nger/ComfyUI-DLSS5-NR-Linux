// Exercise the actual viewer event handlers without installing a browser.
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import vm from "node:vm";
const code=readFileSync(new URL("../web/compare.js",import.meta.url),"utf8").replace(/^import .*$/gm,"");
let registration, controls, dialog, draws=[];
const ctx=new Proxy({measureText:()=>({width:45}), drawImage:(im,...rect)=>draws.push([im.src,...rect])},
  {get:(o,k)=>o[k]||(()=>{})});
class Element {
  constructor(){this.style={};this.clientWidth=600;this.clientHeight=400;this.value=1;this.selectedIndex=0;}
  attachShadow(){const map={};if(!controls)controls=map;return {append(){},querySelector:k=>map[k]??=new Element()};}
  getContext(){return ctx;} setAttribute(){} cloneNode(){return this;} setPointerCapture(){}
  getBoundingClientRect(){return {width:600,height:400,left:0};}
  append(){} showModal(){dialog=this;} remove(){dialog=null;} focus(){}
}
const env={app:{registerExtension:x=>registration=x},api:{apiURL:x=>x},URLSearchParams,devicePixelRatio:1,
    Image:class {constructor(){this.width=600;this.height=400;}set src(v){this.url=v;this.onload();}get src(){return this.url;}},
    document:{createElement:()=>new Element(),body:new Element()},ResizeObserver:class{observe(){}disconnect(){}}};
vm.runInNewContext(code,env);
class Node {addDOMWidget(){return {};}setSize(){}}
registration.beforeRegisterNodeDef(Node,{name:"IceNRCompare"});
const n=new Node();n.onNodeCreated();
const before=[{filename:"a.png",type:"temp"},{filename:"b.png",type:"temp"}];
const after=[{filename:"x.png",type:"output"},{filename:"y.png",type:"output"}];
n.onExecuted({nr_before:before,nr_after:after});
await new Promise(setImmediate);
assert.equal(draws.length,2);
assert.match(draws[1][0],/x.png/);
controls["#pop"].onclick();assert.ok(dialog);
controls.canvas.onpointerdown({pointerId:1,clientX:240,clientY:100});
controls.canvas.onpointerup();
controls["#swap"].onclick();
assert.match(draws.at(-1)[0],/a.png/);
controls.select.selectedIndex=1;controls.select.onchange();
assert.equal(draws.at(-1)[3],300);
controls["#zoom"].value=2;controls["#zoom"].oninput();
assert.equal(draws.at(-1)[3],600);
controls["#next"].onclick();await new Promise(setImmediate);
assert.match(controls.a.href,/y.png/);
controls["#pop"].onclick();assert.equal(dialog,null);
n.onRemoved();
console.log("PASS: wipe, swap, side by side, zoom, batch selection, dialog lifecycle (mock DOM)");
