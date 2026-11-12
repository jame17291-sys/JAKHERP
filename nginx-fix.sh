#!/bin/bash
cp /etc/nginx/sites-available/jakh.net /etc/nginx/sites-available/jakh.net.bak
# Remove the bad line added by the previous sed
sed -i '/location \/api\/ {/d' /etc/nginx/sites-available/jakh.net
sed -i '/proxy_pass/d' /etc/nginx/sites-available/jakh.net
sed -i '/proxy_http_version/d' /etc/nginx/sites-available/jakh.net
sed -i '/proxy_set_header/d' /etc/nginx/sites-available/jakh.net
sed -i '/proxy_cache_bypass/d' /etc/nginx/sites-available/jakh.net

# Now insert it cleanly before the custom error page
sed -i '/Custom error page/i \    location /api/ {\n        proxy_pass http://localhost:3000;\n        proxy_http_version 1.1;\n        proxy_set_header Upgrade $http_upgrade;\n        proxy_set_header Connection "upgrade";\n        proxy_set_header Host $host;\n        proxy_cache_bypass $http_upgrade;\n    }\n' /etc/nginx/sites-available/jakh.net

nginx -t && systemctl reload nginx
