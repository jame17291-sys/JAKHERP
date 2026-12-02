FROM jakh-demo:native-pdf-parent-20261201
USER 0:0
COPY erp-overlay.py pdf_renderer.py parent.json /opt/jakh-r47-release/native-pdf/
RUN /usr/local/bin/python -B /opt/jakh-r47-release/native-pdf/erp-overlay.py
USER 101:101
