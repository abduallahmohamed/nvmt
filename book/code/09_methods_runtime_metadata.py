#!/usr/bin/env python3
"""Annotate an already measured methods run without rerunning or changing numbers.

Example: python3 book/code/09_methods_runtime_metadata.py --cache 09_methods \
  --note 'Score batch finished first; full TeX build overlapped this shared desktop run.'
The metadata reconciliation records its own source and exact input cache hash;
original scientific-emission fingerprints remain in diagnostic_refresh.
"""
import argparse
from diagnostic_metadata import refresh


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cache',required=True,choices=('09_methods','09_methods_fast'))
    ap.add_argument('--note',required=True)
    args=ap.parse_args()
    refresh(__file__,args.cache,{'runtime_conditions':args.note})


if __name__=='__main__':
    main()
