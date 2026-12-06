# Reference values (Bermudan PDE, generate_labels.exact) for 1,000 random labels of data/labels_100k.csv (seed 7).
# usage: python ref_sample.py data/labels_100k.csv OUT.csv
import os, sys
for v in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"): os.environ.setdefault(v,"1")
sys.path[:0] = ["/home/user/options_pricing", "/home/user/options_pricing/experiments"]
import pandas as pd
from concurrent.futures import ProcessPoolExecutor
from generate_labels import exact, spec_of
def one(row):
    return {"id": row["id"], **exact(spec_of(row))}
if __name__ == "__main__":
    d = pd.read_csv(sys.argv[1]); s = d.sample(1000, random_state=7)
    with ProcessPoolExecutor(4) as ex:
        ref = pd.DataFrame(list(ex.map(one, s.to_dict("records"), chunksize=4)))
    s.merge(ref, on="id").to_csv(sys.argv[2], index=False); print("done", len(ref))
