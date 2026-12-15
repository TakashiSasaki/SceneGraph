"""Use the same recognition code, without changing the recipe used on other recordings."""
import argparse
import recognition

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("selection",choices=["pilot","walk","all"])
    p.add_argument("stages",nargs="+",choices=["prepare","D","Q","G","verifyQ","verifyG"])
    args=p.parse_args()
    args.dataset="ego"
    recognition.run(args)
