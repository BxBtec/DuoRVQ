"""Deterministic artist split. Read only the needed ranges of ManyMusic-Stim."""
import argparse
import collections
import csv
import hashlib
import io
import re
import subprocess
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from paths_lab import DATA, WORK, put, sha

URL='https://zenodo.org/records/17425915/files/manymusic-stim-zenodo.zip?download=1'
MTG='https://raw.githubusercontent.com/MTG/mtg-jamendo-dataset/cafd8e20c265ed84f1e61f1c875327971f43a62f/'
INDEX_START=30397010419
INDEX_END=30399107570
COUNT=768
META={
 'raw.tsv':('data/raw_30s.tsv','4673e71953852a2e6c15ece1db8784cc59c6f1f62914e3850b741e36e01fe784'),
 'tracks.txt':('data/download/raw_30s_audio_sha256_tracks.txt','afa8a6d86ad2d6982f71a65525aee75f87387bc7937684b98da960c429d87b6a'),
 'licenses.txt':('audio_licenses.txt','c207c476d1714dfc9061f5ae9f2047c0490bfaa5d861dc090acc786508948933'),
 'many-tail.zip':('', '6f989d0857a70edb35c1e55e8b3a000033ae8d3de0c7821f4a7a05046729902c'),
}


class Slice(io.BytesIO):
    def __init__(self, buf, origin):
        self.origin = origin
        super().__init__(buf)

    def seek(self, offset, whence=0):
        return super().seek(offset-self.origin if whence==0 else offset,whence)+self.origin

    def tell(self):
        return super().tell()+self.origin


def fetch(url,start=None,end=None):
    cmd=['curl','-LfSs','--retry','6','--retry-all-errors','--retry-delay','30',
         '--connect-timeout','30','--speed-limit','2048','--speed-time','90']
    if start is not None:
        cmd+=['--range',f'{start}-{end}','--max-filesize',str(end-start+1)]
    buf=subprocess.check_output(cmd+[url])
    if start is not None and len(buf)!=end-start+1:
        raise ValueError(f'Partial download {start} through {end}')
    return buf


def bootstrap():
    for name,(p,sig) in META.items():
        dst=DATA/name
        if not dst.exists():
            put(dst,fetch(MTG+p) if p else fetch(URL,INDEX_START,INDEX_END))
        if sha(dst)!=sig:
            raise ValueError(f'Metadata mismatch: {dst}')


def rank(key):
    return hashlib.sha256(('audio-pareto-2026-v1/'+key).encode('utf-8')).digest()


def split():
    z=zipfile.ZipFile(Slice((DATA/'many-tail.zip').read_bytes(),INDEX_START))
    entries=[r for r in z.infolist() if re.fullmatch(
        r'manymusic-stim-zenodo/manymusic-dataset/audio/[0-9]+\.mp3',r.filename)]
    ids=[int(Path(t.filename).stem) for t in entries[:COUNT]]
    if len(set(ids))!=COUNT:
        raise ValueError('Unexpected archive layout')
    with (DATA/'raw.tsv').open(encoding='utf8') as f:
        reader=csv.reader(f,delimiter='\t',quoting=csv.QUOTE_NONE)
        next(reader)
        meta={int(row[0][6:]):row for row in reader}
    hashes={s.split()[1]:s.split()[0] for s in (DATA/'tracks.txt').read_text().splitlines()}
    lines=(DATA/'licenses.txt').read_text(encoding='utf8').splitlines()
    credits={s:(lines[i+1].rsplit(' from Jamendo:',1)[0], lines[i+2].split()[-1])
             for i,s in enumerate(lines) if s.endswith('.mp3')}
    grouped=collections.defaultdict(list)
    for t in ids:
        grouped[meta[t][1]].append(t)
    artists=sorted(grouped,key=rank)
    if len(artists)!=525:
        raise ValueError('Unexpected artist count')
    groups=dict(zip(artists,['test']*128+['dev']*32+['train']*(len(artists)-160)))
    rows=[]
    for i,t in enumerate(ids):
        tid,artist,album,p,duration,*tags=meta[t]
        group=groups[artist]
        if group!='train' and t!=min(grouped[artist],key=lambda s:rank(str(s))):
            continue
        if float(duration)<180:
            raise ValueError(p)
        title,license_url=credits[p]
        rows.append(dict(split=group,id=tid,artist=artist,album=album,path=p,seconds=180,
                         sha256=hashes[p],credit=title,license=license_url,
                         genre=','.join(v[8:] for v in tags if v.startswith('genre---')),position=i))
    out=io.StringIO()
    wr=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    wr.writeheader()
    wr.writerows(rows)
    manifest=out.getvalue().encode('utf8')
    if (WORK/'split.csv').exists() and (WORK/'split.csv').read_bytes()!=manifest:
        raise ValueError('Different split already exists')
    put(WORK/'split.csv',manifest)
    print('Manifest',sha(WORK/'split.csv'),collections.Counter(r['split'] for r in rows),flush=True)
    return rows,entries


def download(rows,entries,workers):
    def missing(row):
        p=DATA/row['path']
        return not p.is_file() or sha(p)!=row['sha256']

    def get_chunk(part):
        start=entries[part[0]['position']].header_offset
        end=entries[part[-1]['position']+1].header_offset-1
        b=fetch(URL,start,end)
        # zipfile uses the verified central directory, including CRC and exact lengths.
        with zipfile.ZipFile(Slice((DATA/'many-tail.zip').read_bytes(),INDEX_START)) as z:
            z.fp=Slice(b,start)
            for r in part:
                data=z.read(entries[r['position']].filename)
                if hashlib.sha256(data).hexdigest()!=r['sha256']:
                    raise ValueError(f"{r['id']}: official MTG hash mismatch")
                put(DATA/r['path'],data)
        print('Verified',part[0]['position'],part[-1]['position'],len(part),len(b),flush=True)
    chunks=[]
    for r in rows:
        if not missing(r):
            continue
        if not chunks or len(chunks[-1])>=10 or r['position']!=chunks[-1][-1]['position']+1:
            chunks.append([])
        chunks[-1].append(r)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(get_chunk,chunks))
    if any(missing(r) for r in rows):
        raise ValueError('Missing audio')


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--download',action='store_true')
    arg.add_argument('--jobs',type=int,choices=range(1,5),default=2)
    args=arg.parse_args()
    bootstrap()
    rows,entries=split()
    if args.download:
        download(rows,entries,args.jobs)
