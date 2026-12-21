"""Source-only edition diagnostics. Keep the original hash-based subgroup unchanged."""
from common_wf import *
from music import SRC,D,candidates,member_path,full_hash
import soundfile as sf
import numpy as np

def quality(p,q):
    with sf.SoundFile(p) as left,sf.SoundFile(q) as right:
        assertf((left.samplerate,left.channels,len(left))==(right.samplerate,right.channels,len(right)),(p,q))
        n=different=max_abs=0
        a2=b2=e2=ab=0.
        for first,second in zip(left.blocks(65536,dtype='int32'),right.blocks(65536,dtype='int32')):
            err=first.astype('i8')-second
            different+=int(np.count_nonzero(err))
            max_abs=max(max_abs,int(np.abs(err).max()))
            x,y=first.astype('f8')/(2.**31),second.astype('f8')/(2.**31)
            a2+=np.sum(x*x)
            b2+=np.sum(y*y)
            ab+=np.sum(x*y)
            e2+=np.sum((x-y)**2)
            n+=x.size
        assertf(n==len(left)*2,'Incomplete PCM')
        return dict(samples=n,unequal_values=different,max_abs_16bit_units=max_abs/65536,
              rms_16bit_units=np.sqrt(e2/n)*32768,error_dBFS=10*np.log10(e2/n) if e2 else '',
              cosine=ab/np.sqrt(a2*b2))

def main():
    res=[]
    for r in candidates():
        key=r['id']
        if not r['flac'] or not r['wav']:continue
        folder=SRC/key
        o=read(folder/'primary.json')
        one=o['chosen']
        if not one:continue
        two=read(folder/'second.json')
        aux=dict(samples='',unequal_values='',max_abs_16bit_units='',rms_16bit_units='',error_dBFS='',cosine='')
        if two['status'] in ('identical','different'):
            paths=[member_path(o),folder/'wav'/(f"{two['order']:04d}.wav")]
            for path,it in zip(paths,[one,two]):
                assertf(sha(path)==it['source_sha'] and full_hash(path)==it['native_sha'],key)
            if all(one[f]==two[f] for f in ['frames','rate','channels']):
                aux=quality(*paths)
                assertf((aux['unequal_values']==0)==(two['status']=='identical'),key)
        res.append(dict(id=key,category=two['status'],flac=one['subtype'],wav=two.get('subtype',''),
                     rate=one['rate'],flac_frames=one['frames'],wav_frames=two.get('frames',''),
                     second_exclusion=two.get('reason',''),**aux))
    # Numeric diagnostics are secondary and never used for eligibility.
    print('Checked',len(res),'pairs',writerows(D/'edition-diagnostics.csv',res))
if __name__=='__main__':main()
