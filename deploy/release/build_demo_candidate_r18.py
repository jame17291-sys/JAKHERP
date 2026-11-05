#!/usr/bin/env python3
"""Build/export R18 with the container restart fix; no deployment or SSH."""
import build_demo_candidate as candidate

candidate.SOURCE = 'df529dca63b3e3b1b05640058bbf0f5ec7c42881'
candidate.TAG = 'jakh-demo-candidate:20261105-r18'

if __name__ == '__main__':
    candidate.main()
