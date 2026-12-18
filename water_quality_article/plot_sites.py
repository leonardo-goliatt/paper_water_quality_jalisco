"""Optional site location plot; requires VERIFIED source metadata, never geocodes/guesses."""
import argparse
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from waterml.data import NAMES

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sites",type=Path,required=True)
    p.add_argument("--output",type=Path,default=Path("sites_map.pdf"))
    a=p.parse_args()
    d=pd.read_csv(a.sites)
    required={"body","site_code","latitude","longitude"}
    if not required<=set(d.columns) or d.empty: raise ValueError("Provide verified metadata with required columns")
    if d.duplicated(["body","site_code"]).any(): raise ValueError("Duplicate site keys")
    if not (d.latitude.between(-90,90)&d.longitude.between(-180,180)).all(): raise ValueError("Invalid or missing decimal coordinates")
    if not set(d.body)<=set(NAMES): raise ValueError("Unknown body identifier")
    fig,ax=plt.subplots(figsize=(8,6))
    for b,g in d.groupby("body"):
        ax.scatter(g.longitude,g.latitude,label=NAMES[b],s=35)
    ax.set(xlabel="Longitude (decimal degrees)",ylabel="Latitude (decimal degrees)",
           title="Verified monitoring site coordinates (point map)")
    ax.legend(frameon=False);ax.grid(alpha=.2)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(a.output,bbox_inches="tight");plt.close(fig)
if __name__=="__main__":main()
