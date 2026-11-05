#!/usr/bin/env python3
"""Build/export R19 with restart and private-source permission fixes; no cutover."""
import build_demo_candidate as candidate

candidate.SOURCE = '3ef8ddcac3ae422d3a68e96523f55a4c99f77716'
candidate.TAG = 'jakh-demo-candidate:20261105-r19'

if __name__ == '__main__':
    candidate.main()
