"""Run second-stage return regressions using Russell/$5-screened first-stage forecasts."""
import argparse
from pathlib import Path
import shutil
import run_return_prediction as second_stage
import skew_lib as L


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--T',type=int,nargs='+',default=[12,24,60])
    parser.add_argument('--input',default='results/train_2000_2019/first_stage_russell_price5')
    parser.add_argument('--out',default='results/train_2000_2019/return_prediction_russell_price5')
    args=parser.parse_args(); source=Path(args.input); out=Path(args.out)
    out.mkdir(parents=True,exist_ok=True)
    stage_input=out/'first_stage_input'; stage_input.mkdir(parents=True,exist_ok=True)
    panel=Path(L.RESULTS_DIR)/'panel.parquet'
    if not panel.exists(): raise FileNotFoundError(panel)
    shutil.copy2(panel,stage_input/'panel.parquet')
    for horizon in args.T:
        signal=source/f'signal_T{horizon}.parquet'
        if not signal.exists(): raise FileNotFoundError(signal)
        shutil.copy2(signal,stage_input/signal.name)
    second_stage.run(args.T,stage_input,out)

if __name__=='__main__': main()
