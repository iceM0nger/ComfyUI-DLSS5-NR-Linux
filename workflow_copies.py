"""Build local NR variants of simple ComfyUI 0.4 graphs. Never overwrite workflows."""
import copy
import json
from pathlib import Path
import sys
import uuid


def convert(source):
    graph = copy.deepcopy(source)
    nodes, links = graph["nodes"], graph["links"]
    if graph.get("version") != 0.4 or any(n["type"].startswith("IceNR") for n in nodes):
        raise ValueError("Expected an unmodified v0.4 workflow")
    sinks = [n for n in nodes if n["type"] in ("SaveImage", "PreviewImage") and n.get("mode",0)==0]
    if len(sinks)!=1:
        raise ValueError("Expected one active Preview Image or Save Image")
    sink = sinks[0]
    incoming = [l for l in links if l[3]==sink["id"]]
    if len(incoming)!=1 or incoming[0][5]!="IMAGE":
        raise ValueError("Expected one image input to the output node")
    edge=incoming[0]
    src=next(n for n in nodes if n["id"]==edge[1])
    output=src["outputs"][edge[2]]
    if edge[0] not in output["links"]:
        raise ValueError("Missing source connection")
    index=max([n["id"] for n in nodes]+[graph["last_node_id"]])+1
    lid=max([l[0] for l in links]+[graph["last_link_id"]])+1
    x,y=map(float,sink["pos"])
    example=json.loads((Path(__file__).parent/"examples/DLSS5-NR.json").read_text())
    enhance,compare=example["nodes"][1:]
    enhance.update(id=index,pos=[x,y],order=sink["order"])
    compare.update(id=sink["id"],pos=[x+370,y],order=sink["order"]+1)
    enhance["inputs"][0]["link"]=edge[0]
    edge[3:5]=[index,0]
    output["links"].append(lid)
    links.extend([[lid,src["id"],edge[2],sink["id"],0,"IMAGE"],
                  [lid+1,index,0,sink["id"],1,"IMAGE"]])
    compare["inputs"][0]["link"]=lid
    compare["inputs"][1]["link"]=lid+1
    enhanced_links=[lid+1]
    for link in links:
        if link[1]==sink["id"]:
            if link[2]!=0 or link[5]!="IMAGE":
                raise ValueError("Unexpected outgoing link")
            link[1]=index
            enhanced_links.append(link[0])
    enhance["outputs"][0]["links"]=enhanced_links
    nodes[nodes.index(sink)]=enhance
    nodes.append(compare)
    graph.update(id=str(uuid.uuid4()),revision=0,last_node_id=index,last_link_id=lid+1)
    return graph


def main(root):
    source=root/"MiniMax H3"
    for file in sorted(source.glob("*.json")):
        dest=root/"DLSS5 NR"/(file.stem+" - NR.json")
        if dest.exists() or dest.is_symlink():
            print("Keeping",dest.name)
            continue
        try:
            new=convert(json.loads(file.read_text()))
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("x") as f:
                json.dump(new,f,ensure_ascii=False,indent=2)
            print("Created local copy",dest.name)
        except (ValueError,TypeError,KeyError,StopIteration,IndexError,OSError) as exc:
            print("Skipped",file.name,exc)


if __name__=="__main__":
    main(Path(sys.argv[1]))
