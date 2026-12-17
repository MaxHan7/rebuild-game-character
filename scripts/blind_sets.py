"""Pack independently shuffled groups of PNG files or verify and reveal a finished round.
Every member of one group supplies the same number of images. A second plate can
carry detail views. No images are decoded, painted, resized or recompressed.
"""
import argparse
from pathlib import Path
import hashlib
import json
import random
import re
import secrets
import string
import struct
import zlib
from blind_pair import anonymous_png

def read_json(path):
    def unique(items):
        obj=dict(items)
        if len(obj)!=len(items):raise ValueError('Repeated JSON key in '+str(path))
        return obj
    return json.loads(Path(path).read_text(encoding='utf-8-sig'),object_pairs_hook=unique)

def check(data):
    if not data.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('Expected PNG')
    k=8
    pixels=0
    while k<len(data):
        if k+12>len(data):raise ValueError('Truncated PNG')
        size,=struct.unpack('>I',data[k:k+4])
        end=k+8+size
        tag=data[k+4:k+8]
        if end+4>len(data) or zlib.crc32(data[k+4:end])!=int.from_bytes(data[end:end+4],'big'):
            raise ValueError('Broken PNG data')
        if k==8:
            if tag!=b'IHDR' or size!=13:raise ValueError('Missing PNG header')
            dimensions=struct.unpack('>II',data[16:24])
            if not all(dimensions):raise ValueError('Invalid PNG dimensions')
        elif tag==b'IHDR':raise ValueError('Repeated PNG header')
        k=end+4
        if tag==b'IDAT':pixels+=size
        if tag==b'IEND':
            if size or len(data)!=k or not pixels:raise ValueError('Invalid PNG end')
            return dimensions
    raise ValueError('Incomplete PNG')
def digest(v):
    return hashlib.sha256(v).hexdigest()

def prepare(manifest):
    obj=read_json(manifest)
    if not isinstance(obj,list) or not obj:raise ValueError('Expected non-empty list of groups')
    groups=[]
    for group in obj:
        if not isinstance(group,dict) or not 2<=len(group)<=26:
            raise ValueError('Supply 2 to 26 named roles per group')
        rows=[]
        seen=set()
        for role,paths in group.items():
            if not role.strip():raise ValueError('Missing role')
            if not isinstance(paths,list) or not 1<=len(paths)<10:raise ValueError('Supply 1 to 9 views per role')
            views=[]
            for path in paths:
                src=(manifest.parent/path).resolve()
                try:data=anonymous_png(src)
                except (AssertionError,struct.error) as exc:raise ValueError('Expected PNG') from exc
                check(data)
                sha=digest(data)
                if sha in seen:raise ValueError('Duplicate candidates or repeated views')
                seen.add(sha)
                views.append((src,data))
            rows.append((role,views))
        if len({len(v) for _,v in rows})!=1:raise ValueError('Unequal number of views')
        groups.append(rows)
    return groups

def run(root,name,manifest,count):
    if type(count)!=int or count<1 or not re.fullmatch(r'[A-Za-z0-9_-]+',name):
        raise ValueError('Invalid count or trial ID')
    key=root/'work'/('key_'+name+'.json')
    if key.exists():raise FileExistsError('Reserve a new round identifier')
    groups=prepare(manifest)
    rng=random.SystemRandom()
    variants=[]
    for group in groups:
        # Random reassignment without equal letters for each role until every
        # reviewer in a block has seen a different ordering.
        indices=list(range(len(group)))
        perm=[]
        while len(perm)<count:
            rng.shuffle(indices)
            offsets=list(range(len(indices)))
            rng.shuffle(offsets)
            for i in offsets:perm.append(indices[i:]+indices[:i])
        variants.append(perm)
    key.parent.mkdir(parents=True,exist_ok=True)
    packets={}
    for reviewer in range(count):
        code=secrets.token_hex(6)
        target=root/'Review'/code
        target.mkdir(parents=True)
        records={}
        for gi,(rows,ordering) in enumerate(zip(groups,variants),1):
            for letter,idx in zip(string.ascii_uppercase,ordering[reviewer]):
                role,views=rows[idx]
                for j,(src,data) in enumerate(views,1):
                    label=(str(gi) if len(groups)>1 else '')+letter+(str(j) if j>1 else '')
                    (target/(label+'.png')).write_bytes(data)
                    records[label]=dict(role=role,file=str(src),sha256=digest(data))
        packets[code]=records
    with key.open('x',encoding='utf8')as out:json.dump(packets,out,ensure_ascii=False,indent=2)
    for code in packets:print(root/'Review'/code)

def _check_layout(plates,layout,paired):
    groups={''} if len(layout)==1 else {str(i+1) for i in range(len(layout))}
    if set(layout)!=groups or (paired and len(layout)!=1):
        raise ValueError('Missing or unexpected group')
    for prefix,arms in layout.items():
        n=len(arms)
        if n<2 or (paired and n!=2) or set(arms)!=set(string.ascii_uppercase[:n]):
            raise ValueError('Missing or unexpected arm')
        views={''}|{str(i+1) for i in range(1,len(arms['A']))}
        for letter,suffixes in arms.items():
            if suffixes!=views:raise ValueError('Expected equal, consecutive views')
            if len({plates[prefix+letter+s] for s in views})!=1:raise ValueError('Mixed role labels')

def reveal(root,name,*,paired=False,guides=None):
    if not re.fullmatch(r'[A-Za-z0-9_-]+',name):raise ValueError('Bad trial id')
    packets=read_json(root/'work'/('key_'+name+'.json'))
    if not isinstance(packets,dict) or not packets:raise ValueError('Empty packet set')
    result={}
    reference=None
    # Only use this option for explicitly declared, external reference
    # plates, identical for all readers. They never count as A/B targets.
    if guides is None:guides={}
    elif (not paired or not isinstance(guides,dict) or not guides or
          any(not re.fullmatch(r'R[1-9]\.png',k) or not re.fullmatch(r'[0-9a-f]{64}',v)
              for k,v in guides.items())):
        raise ValueError('Invalid guide records')
    for code,records in packets.items():
        if not re.fullmatch('[0-9a-f]{8,16}',code):raise ValueError('Bad packet name')
        if not isinstance(records,dict) or not records:raise ValueError('Empty packet')
        result[code]={}
        folder=root/'Review'/code
        fingerprints={}
        layout={}
        sizes={}
        for label,row in records.items():
            if not isinstance(row,dict):raise ValueError('Bad plate record')
            role=row.get('role',row.get('source'))
            if not isinstance(role,str) or not role.strip():raise ValueError('Missing role')
            if 'sha256' not in row:raise ValueError('Missing fingerprint')
            for k,val in row.items():
                if not re.fullmatch('sha256[0-9]*',k):continue
                plate=label+k[6:]  # Also support older keys with sha2562 on the main label.
                match=re.fullmatch(r'([1-9][0-9]*|)([A-Z])([2-9]?)',plate)
                if not match or plate in result[code]:raise ValueError('Bad or repeated plate name')
                group,letter,view=match.groups()
                layout.setdefault(group,{}).setdefault(letter,set()).add(view)
                data=(folder/(plate+'.png')).read_bytes()
                size=check(data)
                if digest(data)!=val:raise ValueError('Mismatched image in '+code)
                if paired and sizes.setdefault(view,size)!=size:raise ValueError('Unequal view dimensions')
                if (group,role,view) in fingerprints:raise ValueError('Repeated role in a view')
                fingerprints[group,role,view]=val
                result[code][plate]=role
        _check_layout(result[code],layout,paired)
        expected={k+'.png' for k in result[code]}
        if set(guides)&expected or {p.name for p in folder.glob('*.png')}!=expected|set(guides):
            raise ValueError('Unexpected plate in '+code)
        for label,sha in guides.items():
            data=(folder/label).read_bytes()
            check(data)
            if digest(data)!=sha or sha in fingerprints.values() or list(guides.values()).count(sha)>1:
                raise ValueError('Mismatched or repeated guide in '+code)
        if paired and len(set(fingerprints.values()))!=len(fingerprints):
            raise ValueError('Duplicate candidates or repeated views')
        if reference is None:reference=fingerprints
        elif reference!=fingerprints:raise ValueError('Different views across packets')
    return result
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('name')
    ap.add_argument('--root',type=Path,required=True)
    ap.add_argument('--count',type=int,default=2)
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--manifest',type=Path)
    mode.add_argument('--reveal',action='store_true')
    args=ap.parse_args()
    if args.count<1 or not re.fullmatch(r'[A-Za-z0-9_-]+',args.name):ap.error('Invalid count or trial ID')
    if args.reveal:print(json.dumps(reveal(args.root,args.name),ensure_ascii=False,indent=2))
    else:run(args.root,args.name,args.manifest,args.count)
