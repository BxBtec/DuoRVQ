"""Read-only extraction of the frozen RVQ dictionaries for initialization."""
from paths_lab import WORK
import sys
import numpy as np


def load(kind):
    if kind=='mn':
        import moss
        return moss.books()
    if kind=='ec':
        import torch
        from encodec import EncodecModel
        torch.set_num_threads(1)
        model=EncodecModel.encodec_model_48khz()
        return np.stack([q._codebook.embed.detach().numpy() for q in model.quantizer.vq.layers[:4]])
    if kind=='ss':
        from absl import logging
        logging.set_verbosity(logging.ERROR)
        import tensorflow as tf
        q=tf.saved_model.load(str(WORK/'ss/quantizer'))
        return np.stack([v.embeddings.numpy().T for v in q._quantizers[:12]])
    raise ValueError(kind)


if __name__=='__main__':
    kind=sys.argv[1]
    x=load(kind)
    assert x.shape in [(4,1024,128),(12,1024,256),(16,1024,8)]
    np.save(WORK/(kind+'-books.npy'),x)
    print(kind,x.shape,np.percentile(np.linalg.norm(x,axis=-1),[10,50,90],axis=1))
