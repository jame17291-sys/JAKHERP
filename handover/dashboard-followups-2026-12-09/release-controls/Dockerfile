FROM jakh-demo:dashboard-followups-parent-20261209
USER 0:0
COPY erp-overlay.py payload.json parent.json /opt/jakh-r47-release/dashboard-followups/
COPY payload /opt/jakh-r47-release/dashboard-followups/payload
RUN /usr/local/bin/python -B /opt/jakh-r47-release/dashboard-followups/erp-overlay.py
USER 101:101
