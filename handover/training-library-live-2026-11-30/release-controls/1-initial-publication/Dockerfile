FROM jakh-demo:arabic-training-parent-20261130
USER 0:0
COPY erp-overlay.py erp-training.patch training.py media-manifest.json parent.json /opt/jakh-r47-release/arabic-training/
RUN /usr/local/bin/python -B /opt/jakh-r47-release/arabic-training/erp-overlay.py
USER 101:101
