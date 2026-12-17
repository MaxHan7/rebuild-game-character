"""Blind review packs. Copy the two PNGs byte for byte except ancillary metadata, never change their pixels."""
import argparse,hashlib,json,struct,os,random,secrets
from pathlib import Path
def anonymous_png(file):
    raw=file.read_bytes()
    assert raw[:8]==b'\x89PNG\r\n\x1a\n',file
    parts=[raw[:8]];k=8
    while k<len(raw):
        n=struct.unpack('>I',raw[k:k+4])[0]
        kind=raw[k+4:k+8]
        if kind not in (b'tEXt',b'zTXt',b'iTXt',b'tIME',b'eXIf'):parts.append(raw[k:k+n+12])
        k+=n+12
    return b''.join(parts)
def pack(name,source,render,n,lab):
    if n<1 or Path(name).name!=name:raise ValueError("Expected a local trial name and a positive count")
    (lab/"work").mkdir(parents=True,exist_ok=True)
    dest=lab/"work"/("key_"+name+".json")
    if dest.exists():raise ValueError("Do not overwrite an earlier key")
    answer={}
    for _ in range(n):
        uid=secrets.token_hex(4)
        path=lab/'Review'/uid
        path.mkdir(parents=True)
        sequence=[('source',source),('render',render)]
        random.SystemRandom().shuffle(sequence)
        answer[uid]={}
        for i,(role,file)in enumerate(sequence):
            label='AB'[i]
            data=anonymous_png(file)
            (path/(label+'.png')).write_bytes(data)
            answer[uid][label]=dict(role=role,file=str(file),sha256=hashlib.sha256(data).hexdigest())
        print(path)
    dest=lab/'work'/('key_'+name+'.json')
    if dest.exists():raise ValueError('Do not overwrite an earlier key')
    dest.write_text(json.dumps(answer,indent=2))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('name');parser.add_argument('render',type=Path)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument('--count',type=int,default=2)
    args=parser.parse_args();pack(args.name,args.source,args.render,args.count,args.root)
