# Στατικό site σε Cloud Run. Καμία εφαρμογή, κανένα runtime — μόνο ένας web server
# πάνω σε 812 KB αρχείων που έχουν ήδη χτιστεί. Η εικόνα μένει σκόπιμα ελάχιστη:
# ό,τι δεν υπάρχει δεν χρειάζεται patching.
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY dist/ /usr/share/nginx/html/
