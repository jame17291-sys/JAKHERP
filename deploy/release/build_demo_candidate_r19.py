#!/usr/bin/env python3
"""Build/export R19 with restart and private-source permission fixes; no cutover."""
import build_demo_candidate as candidate

candidate.SOURCE = 'e9b54f34f2ae71900acfcbcee1db288a4c756327'
candidate.TAG = 'jakh-demo-candidate:20261105-r19'

if __name__ == '__main__':
    candidate.main()
