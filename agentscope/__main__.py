import argparse
import logging
from .dataset import SEED, generate, save_dataset
from .experiment import run_experiment
from .storage import path

def main() -> None:
    parser=argparse.ArgumentParser(description="AgentScope local experiments")
    parser.add_argument("action",choices=["generate","evaluate","report","reset"])
    parser.add_argument("--seed",type=int,default=SEED)
    parser.add_argument("--ollama",action="store_true")
    parser.add_argument("--confirm",action="store_true")
    args=parser.parse_args()
    logging.basicConfig(level=logging.INFO,format="%(levelname)s %(message)s")
    if args.action=="generate":
        save_dataset(generate(args.seed))
    elif args.action=="evaluate":
        run_experiment(args.seed,args.ollama)
    elif args.action=="report":
        from .report import build
        build()
    else:
        if not args.confirm:
            parser.error("Reset archives the local database. Pass --confirm.")
        if path().exists():
            from time import time_ns
            path().rename(path().with_suffix(f".{time_ns()}.bak"))
        run_experiment(args.seed)

if __name__=="__main__":
    main()
