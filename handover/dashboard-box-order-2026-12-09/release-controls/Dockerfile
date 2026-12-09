FROM jakh-demo:dashboard-order-parent-20261209
USER 0:0
COPY erp-overlay.py payload.json parent.json /opt/jakh-r47-release/dashboard-order/
COPY payload /opt/jakh-r47-release/dashboard-order/payload
RUN /usr/local/bin/python -B /opt/jakh-r47-release/dashboard-order/erp-overlay.py
USER 101:101
