FROM jakh-demo:checked-fixes-parent-20261202
USER 0:0
COPY erp-overlay.py payload.json parent.json /opt/jakh-r47-release/checked-fixes/
COPY payload /opt/jakh-r47-release/checked-fixes/payload
RUN /usr/local/bin/python -B /opt/jakh-r47-release/checked-fixes/erp-overlay.py
USER 101:101
