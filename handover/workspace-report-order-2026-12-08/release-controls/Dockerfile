FROM jakh-demo:workspace-order-parent-20261208
USER 0:0
COPY erp-overlay.py payload.json parent.json /opt/jakh-r47-release/workspace-order/
COPY payload /opt/jakh-r47-release/workspace-order/payload
RUN /usr/local/bin/python -B /opt/jakh-r47-release/workspace-order/erp-overlay.py
USER 101:101
