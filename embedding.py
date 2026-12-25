from pathlib import Path
from functools import lru_cache
from urllib.request import urlretrieve
import os

folder = Path(__file__).parent/'weights'

if __name__=='__main__':
    folder.mkdir(exist_ok=True)
    for name in ('tokenizer.json','onnx/model.onnx'):
        target = folder/Path(name).name
        if not target.exists():
            temp = target.with_suffix('.partial')
            urlretrieve('https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/'+name,temp)
            temp.replace(target)

@lru_cache(maxsize=1)
def load():
    import onnxruntime as ort
    from tokenizers import Tokenizer
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    session = ort.InferenceSession(str(folder/'model.onnx'),options,providers=['CPUExecutionProvider'])
    tokenizer = Tokenizer.from_file(str(folder/'tokenizer.json'))
    tokenizer.enable_truncation(max_length=64)
    tokenizer.enable_padding()
    return session,tokenizer

@lru_cache(maxsize=1000)
def vector(title):
    import numpy as np
    session,tokenizer = load()
    tokens = tokenizer.encode(title)
    inputs = {'input_ids':[tokens.ids],'attention_mask':[tokens.attention_mask],'token_type_ids':[tokens.type_ids]}
    output = session.run(None,{key:np.array(val,dtype='int64') for key,val in inputs.items()})[0]
    mean = output[0].mean(axis=0)
    return mean/np.linalg.norm(mean)

def score(a,b,lexical):
    if os.getenv('GROUPING','minilm')=='minilm' and (folder/'model.onnx').exists():
        try:
            return float(vector(a)@vector(b)) if lexical>0.35 else 0
        except Exception:
            pass
    return lexical if lexical>=0.55 else 0


