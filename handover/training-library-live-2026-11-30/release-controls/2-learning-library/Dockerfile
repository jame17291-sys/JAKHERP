FROM jakh-demo:learning-library-parent-20261130
USER 0:0
COPY erp-overlay.py erp-training.patch training_library.py media-manifest.json parent.json /opt/jakh-r47-release/learning-library/
RUN /usr/local/bin/python -B /opt/jakh-r47-release/learning-library/erp-overlay.py
USER 101:101
