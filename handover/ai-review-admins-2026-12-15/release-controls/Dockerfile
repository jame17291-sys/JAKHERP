FROM jakh-demo:ai-review-admins-parent-20261215
USER 0:0
COPY erp-overlay.py payload.json parent.json /opt/jakh-r47-release/ai-review-admins/
COPY payload /opt/jakh-r47-release/ai-review-admins/payload
RUN /usr/local/bin/python -B /opt/jakh-r47-release/ai-review-admins/erp-overlay.py
USER 101:101
