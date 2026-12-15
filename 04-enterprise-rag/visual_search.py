"""Optional true ColPali page-image retrieval, separate from lightweight OCR mode.
Use only a fictional local corpus and a trusted manifest. CLI role is a simulation.
"""
import argparse,json
from pathlib import Path

def select_documents(manifest,role):
    root=manifest.parent.resolve()
    records=json.loads(manifest.read_text())
    if not isinstance(records,list):raise ValueError("Manifest must be a list")
    docs=[]
    for row in records:
        if row.get("role") not in ("all",role):continue
        if not isinstance(row.get("id"),str) or not isinstance(row.get("path"),str):raise ValueError("Invalid manifest entry")
        path=(root/row["path"]).resolve()
        if not path.is_relative_to(root) or path.suffix.lower() not in (".png",".jpg",".jpeg"):raise ValueError("Use local images under the manifest folder")
        if not path.is_file() or path.stat().st_size>5*1024*1024:raise ValueError("Missing or oversized image")
        docs.append((row["id"],path))
    if not 1<=len(docs)<=20:raise ValueError("Provide 1–20 authorized page images")
    return docs

def search(question,manifest,role,device):
    # Loads the open visual retrieval model only on explicit use.
    import torch
    from PIL import Image
    from transformers import ColPaliForRetrieval,ColPaliProcessor
    docs=select_documents(manifest,role)
    model_name="vidore/colpali-v1.3-hf"
    processor=ColPaliProcessor.from_pretrained(model_name)
    model=ColPaliForRetrieval.from_pretrained(model_name).to(device).eval()
    query_inputs=processor(text=[question],return_tensors="pt").to(device)
    scores=[]
    with torch.inference_mode():
        query_vector=model(**query_inputs).embeddings
        # Index one page at a time to avoid batch-related memory spikes.
        for pk,path in docs:
            with Image.open(path) as raw:
                if raw.width*raw.height>10_000_000:raise ValueError("Page image exceeds 10 megapixels")
                image=raw.convert("RGB")
                inputs=processor(images=[image],return_tensors="pt").to(device)
                visual=model(**inputs).embeddings
                score=processor.score_retrieval(query_vector,visual)[0,0].item()
                scores.append({"id":pk,"page":path.name,"score":score})
    return sorted(scores,key=lambda x:x["score"],reverse=True)[:5]
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("question");p.add_argument("--manifest",type=Path,required=True);p.add_argument("--role",choices=["employee","finance"],default="employee");p.add_argument("--device",choices=["cpu","cuda","mps"],default="cpu")
    a=p.parse_args();print(json.dumps(search(a.question,a.manifest,a.role,a.device),indent=2))
