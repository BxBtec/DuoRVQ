"""Deterministic test signal. No recordings or learned data."""
import numpy as np
import soundfile as sf

SR=48_000

def fixture(path):
    # Generated tones and filtered noise. No recordings or learned data.
    n=6*SR
    t=np.arange(n)/SR
    out=[]
    for j in range(3):
        base=138.59*2**(j/12)
        env=(.65+.35*np.cos(2*np.pi*(2+.1*j)*t))*(np.sin(np.pi*t/6)**.3)
        rng=np.random.default_rng(913+j)
        noise=np.diff(rng.standard_normal((n+1,2)),axis=0)*.014
        channels=[]
        for c in range(2):
            theta=2*np.pi*(base*t+1.7*np.sin(t*2+c*.34)+c*.083)
            x=sum(np.sin(theta*i+j*i*.14)/i for i in (1,2,3,5,8))
            z=.18*np.cos(2*np.pi*((311+53*j)*t+(15+11*c)*t**2))
            channels.append(env*(.28*x+z+noise[:,c]))
        out.append(np.stack(channels,axis=1))
    sf.write(path,np.concatenate(out),SR,subtype='PCM_16')
