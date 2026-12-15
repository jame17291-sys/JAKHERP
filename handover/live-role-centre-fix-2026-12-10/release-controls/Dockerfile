FROM jakh-demo:role-centre-fix-parent-20261210
USER 0:0
COPY erp-overlay.py payload.json parent.json /opt/jakh-r47-release/role-centre-fix/
COPY payload /opt/jakh-r47-release/role-centre-fix/payload
RUN /usr/local/bin/python -B /opt/jakh-r47-release/role-centre-fix/erp-overlay.py
USER 101:101
