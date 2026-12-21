"""Fetch and check pinned public weights. Never execute repository code."""
from paths_lab import WORK,REPORT,sha
from pathlib import Path
import argparse,hashlib,subprocess,json,zipfile

MOSS_URL='https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX/resolve/ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae/'
MOSS={
 'moss_audio_tokenizer_decode_full.onnx':'0fbbafe3fd4afa2a019af5c5ced204af6e2d1db044fa40f021525d2aee95b4ac',
 'moss_audio_tokenizer_encode.onnx':'eadea4a645abdcf98714c7aead122ee2ce7da6e080f9f80b977cd1ca8e19473a',
 'moss_audio_tokenizer_decode_shared.data':'e69d52e0f4e84ca27850557ee54face46632d3a5a16c89bd246c7c408466dcad',
 'moss_audio_tokenizer_encode.data':'aa751265b2bab2887eac224484546b194875aa7494b607115439b3dc6b228a2c'}
META_URL='https://dl.fbaipublicfiles.com/encodec/v0/'
META={'encodec_48khz-7e698e3e.th':'7e698e3eb4399126705ace95fd10d59cfdfdfc92e741787b0d6af0da81bc0961',
      'encodec_lm_48khz-7add9fc3.th':'7add9fc31576e8ead38fe21256617c257bb356b12b589bcc7dc2e3ed022e6225'}
SS_URL='https://huggingface.co/google/magenta-realtime/resolve/main/savedmodels/ssv2_48k_stereo/'
ZIPS={
 'Audio-Pareto-Laboratorio.zip':('f8e97f54d199ee78c09efadcb9a39ac5821371510f834722d7a7fae415ed43a3',WORK),
 'Audio-Pareto-Auditoria.zip':('1cc5c6d9caad2d4131bede810a1d39e34b9051389fa3a2eb8623dfa17742c1ff',WORK/'audit38')}


def weights(root,url,expected,limit=None):
    for name,digest in expected.items():
        target=root/name
        if not target.is_file():
            target.parent.mkdir(parents=True,exist_ok=True)
            tmp=target.with_name(target.name+'.part')
            speed=['--limit-rate',limit] if limit else []
            subprocess.run(['curl','-LfSs',*speed,'--retry','4','--retry-all-errors',
                            '--connect-timeout','30','--speed-limit','1000','--speed-time','120',
                            url+name,'-o',str(tmp)],check=True)
            if sha(tmp)!=digest:
                raise ValueError(f'Download hash mismatch for {name}')
            tmp.replace(target)
        if sha(target)!=digest:
            raise ValueError(f'Wrong weights: {name}')
        print('Verified',name,target.stat().st_size,flush=True)


def extract():
    for name,(digest,out) in ZIPS.items():
        src=REPORT/name
        if sha(src)!=digest:
            raise ValueError('Unrecognized archive '+name)
        with zipfile.ZipFile(src) as z:
            for item in z.infolist():
                filename=Path(item.filename)
                if filename.is_absolute() or '..' in filename.parts:
                    raise ValueError('Unsafe member name')
                if item.is_dir(): continue
                dest=out/filename
                data=z.read(item)
                if dest.exists():
                    if dest.read_bytes()!=data:
                        raise ValueError(f'Existing file differs: {dest}')
                    continue
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(data)
        print('Verified and extracted',name,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('groups',nargs='+',choices=['ec','ss','mn','archives'])
    for g in parser.parse_args().groups:
        if g=='ec':weights(WORK/'torch/hub/checkpoints',META_URL,META)
        if g=='mn':weights(WORK/'moss',MOSS_URL,MOSS)
        if g=='ss':weights(WORK/'ss',SS_URL,json.loads((WORK/'Audio-Pareto/ss-hashes.json').read_text()))
        if g=='archives':extract()
