"""CONVERGENCE-042 fixed worker: read pinned fixtures and emit exact report.

No dynamic imports, shell, or candidate program execution.
"""
import sys
from replay042 import replay_worker,canonical,Hold

def main(argv):
    if len(argv)!=8:return 2
    try:
        _,snapshot,snapshot_sha,baseline,candidate,cases,cases_sha,threshold=argv
        result=replay_worker(snapshot,snapshot_sha,baseline,candidate,cases,
                             cases_sha,int(threshold))
        sys.stdout.buffer.write(canonical(result))
        return 0
    except (Hold,OSError,ValueError,KeyError,TypeError):
        return 2
if __name__=="__main__":sys.exit(main(sys.argv))
