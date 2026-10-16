#!/bin/sh
# Author: 9M2PJU - https://hamradio.my
# =============================================================================
# OpenTAKServer FreeBSD Native / Jail Installer
#
# Usage (run as root inside FreeBSD host or Jail):
#   sh scripts/install-freebsd-jail.sh
# or:
#   curl -fsSL https://raw.githubusercontent.com/9M2PJU/9M2PJU-OpenTAKServer-Docker/main/scripts/install-freebsd-jail.sh | sh
# =============================================================================

set -e

echo "============================================"
echo "  OpenTAKServer FreeBSD Native Installer"
echo "============================================"

if [ "$(id -u)" -ne 0 ]; then
    echo "ERROR: This script must be run as root." >&2
    exit 1
fi

if [ "$(uname -s)" != "FreeBSD" ]; then
    echo "ERROR: This script is intended for FreeBSD systems only." >&2
    exit 1
fi

OTS_VERSION="1.7.13"
OTS_UI_VERSION="v1.7.5"
OTS_USER="ots"
OTS_GROUP="ots"
OTS_DATA_DIR="/var/db/ots"
OTS_LOG_DIR="/var/log/ots"
OTS_VENV_DIR="/usr/local/share/ots/venv"
OTS_UI_DIR="/usr/local/www/opentakserver"

# Generate random secure passwords
generate_secret() {
    python3.11 -c "import secrets; print(secrets.token_hex($1))" 2>/dev/null || \
    openssl rand -hex "$1" 2>/dev/null || \
    jot -r -c "$1" a z | tr -d '\n'
}

PG_PASSWORD=$(generate_secret 16)
RMQ_PASSWORD=$(generate_secret 16)
SECRET_KEY=$(generate_secret 32)
SALT=$(generate_secret 16)

echo "==> Step 1: Installing FreeBSD binary packages via pkg..."
export ASSUME_ALWAYS_YES=YES
pkg update -f
pkg install -y \
    python311 \
    py311-pip \
    py311-virtualenv \
    py311-setuptools \
    postgresql16-server \
    rabbitmq \
    nginx \
    openssl \
    curl \
    unzip \
    git \
    sudo

echo "==> Step 2: Setting up dedicated '${OTS_USER}' system user..."
if ! pw group show "${OTS_GROUP}" >/dev/null 2>&1; then
    pw groupadd "${OTS_GROUP}"
fi
if ! pw user show "${OTS_USER}" >/dev/null 2>&1; then
    pw useradd "${OTS_USER}" -g "${OTS_GROUP}" -d "${OTS_DATA_DIR}" -s /usr/sbin/nologin -c "OpenTAKServer Daemon User"
fi

mkdir -p "${OTS_DATA_DIR}" "${OTS_LOG_DIR}" "${OTS_UI_DIR}" /usr/local/share/ots
chown -R "${OTS_USER}:${OTS_GROUP}" "${OTS_DATA_DIR}" "${OTS_LOG_DIR}" /usr/local/share/ots

echo "==> Step 3: Initializing and starting PostgreSQL 16..."
sysrc postgresql_enable="YES"
if [ ! -d "/var/db/postgres/data16" ] && [ ! -d "/var/db/postgres/data" ]; then
    /usr/local/etc/rc.d/postgresql initdb
fi
service postgresql restart || service postgresql start

# Configure Postgres database and user
echo "  Configuring PostgreSQL database 'ots'..."
su -l postgres -c "psql -tc \"SELECT 1 FROM pg_roles WHERE rolname='${OTS_USER}'\" | grep -q 1 || psql -c \"CREATE USER ${OTS_USER} WITH PASSWORD '${PG_PASSWORD}';\""
su -l postgres -c "psql -tc \"SELECT 1 FROM pg_database WHERE datname='ots'\" | grep -q 1 || psql -c \"CREATE DATABASE ots OWNER ${OTS_USER};\""
su -l postgres -c "psql -c \"ALTER USER ${OTS_USER} WITH PASSWORD '${PG_PASSWORD}';\""

echo "==> Step 4: Initializing and starting RabbitMQ..."
sysrc rabbitmq_enable="YES"
service rabbitmq restart || service rabbitmq start

# Wait for rabbitmq to initialize
sleep 5
echo "  Configuring RabbitMQ user '${OTS_USER}'..."
rabbitmqctl add_user "${OTS_USER}" "${RMQ_PASSWORD}" 2>/dev/null || rabbitmqctl change_password "${OTS_USER}" "${RMQ_PASSWORD}"
rabbitmqctl set_user_tags "${OTS_USER}" administrator
rabbitmqctl set_permissions -p / "${OTS_USER}" ".*" ".*" ".*"

echo "==> Step 5: Setting up Python virtualenv & OpenTAKServer ${OTS_VERSION}..."
if [ ! -d "${OTS_VENV_DIR}" ]; then
    python3.11 -m venv "${OTS_VENV_DIR}"
fi
"${OTS_VENV_DIR}/bin/pip" install --upgrade pip setuptools wheel
"${OTS_VENV_DIR}/bin/pip" install "opentakserver==${OTS_VERSION}" "psycopg[binary]" pyyaml
"${OTS_VENV_DIR}/bin/python" -c "
import os, site
site_packages = site.getsitepackages()[0]
for file_rel in ['opentakserver/app.py', 'opentakserver/cot_parser/cot_parser.py']:
    path = os.path.join(site_packages, file_rel)
    if os.path.exists(path):
        with open(path, 'r') as f:
            c = f.read()
        c = c.replace(
            'message_queue=\"amqp://\" + app.config.get(\"OTS_RABBITMQ_SERVER_ADDRESS\"),',
            'message_queue=f\"amqp://{__import__(\x27urllib.parse\x27).parse.quote_plus(str(app.config.get(\x27OTS_RABBITMQ_USERNAME\x27, \x27guest\x27)))}:{__import__(\x27urllib.parse\x27).parse.quote_plus(str(app.config.get(\x27OTS_RABBITMQ_PASSWORD\x27, \x27guest\x27)))}@{app.config.get(\x27OTS_RABBITMQ_SERVER_ADDRESS\x27, \x27127.0.0.1\x27)}\",'
        ).replace(
            'sio = SocketIO(message_queue=\"amqp://\" + app.config.get(\"OTS_RABBITMQ_SERVER_ADDRESS\"))',
            'sio = SocketIO(message_queue=f\"amqp://{__import__(\x27urllib.parse\x27).parse.quote_plus(str(app.config.get(\x27OTS_RABBITMQ_USERNAME\x27, \x27guest\x27)))}:{__import__(\x27urllib.parse\x27).parse.quote_plus(str(app.config.get(\x27OTS_RABBITMQ_PASSWORD\x27, \x27guest\x27)))}@{app.config.get(\x27OTS_RABBITMQ_SERVER_ADDRESS\x27, \x27127.0.0.1\x27)}\")'
        )
        with open(path, 'w') as f:
            f.write(c)
"

echo "==> Step 6: Deploying OpenTAKServer-UI ${OTS_UI_VERSION}..."
TMP_ZIP="/tmp/opentakserver-ui.zip"
curl -fsSL "https://github.com/brian7704/OpenTAKServer-UI/releases/download/${OTS_UI_VERSION}/opentakserver-ui.zip" -o "${TMP_ZIP}"
unzip -q -o "${TMP_ZIP}" -d "${OTS_UI_DIR}"
rm -f "${TMP_ZIP}"
chown -R www:www "${OTS_UI_DIR}"

echo "==> Step 7: Generating configuration file at ${OTS_DATA_DIR}/config.yml..."
CONFIG_FILE="${OTS_DATA_DIR}/config.yml"

cat <<EOF > "${CONFIG_FILE}"
SQLALCHEMY_DATABASE_URI: postgresql+psycopg://${OTS_USER}:${PG_PASSWORD}@localhost/ots
OTS_RABBITMQ_SERVER_ADDRESS: localhost
OTS_RABBITMQ_USERNAME: ${OTS_USER}
OTS_RABBITMQ_PASSWORD: ${RMQ_PASSWORD}
OTS_DATA_FOLDER: ${OTS_DATA_DIR}
OTS_LISTENER_ADDRESS: 0.0.0.0
OTS_LISTENER_PORT: 8081
OTS_CA_PASSWORD: atakatak
OTS_CA_ORGANIZATION: MyOrg
OTS_CA_CITY: MyCity
OTS_CA_STATE: MyState
OTS_CA_COUNTRY: US
OTS_SECRET_KEY: ${SECRET_KEY}
OTS_SECURITY_PASSWORD_SALT: ${SALT}
SECRET_KEY: ${SECRET_KEY}
SECURITY_PASSWORD_SALT: ${SALT}
OTS_MEDIAMTX_ENABLE: false
EOF

chown "${OTS_USER}:${OTS_GROUP}" "${CONFIG_FILE}"
chmod 600 "${CONFIG_FILE}"

echo "==> Step 8: Running database migrations and generating CA..."
export OTS_DATA_FOLDER="${OTS_DATA_DIR}"
"${OTS_VENV_DIR}/bin/python3" -c "
import os
os.environ['OTS_DATA_FOLDER'] = '${OTS_DATA_DIR}'
from opentakserver.app import create_app
app = create_app(cli=False)
print('DB migrations completed.')
"

"${OTS_VENV_DIR}/bin/python3" -c "
import os, logging
from opentakserver.defaultconfig import DefaultConfig
from opentakserver.certificate_authority import CertificateAuthority
import yaml

data_folder = '${OTS_DATA_DIR}'
config_file = os.path.join(data_folder, 'config.yml')
with open(config_file) as f:
    config = yaml.safe_load(f) or {}

class App:
    config = DefaultConfig.__dict__.copy()
    config.update(config)
    config['OTS_CA_FOLDER'] = os.path.join(data_folder, 'ca')
    def __init__(self):
        for k, v in self.config.items():
            if k.isupper():
                setattr(self, k, v)

app = App()
ca = CertificateAuthority(logging.getLogger(), app)
if not os.path.exists(os.path.join(data_folder, 'ca', 'ca.pem')):
    ca.create_ca()
    print('CA created successfully.')
else:
    print('CA already exists.')
"
chown -R "${OTS_USER}:${OTS_GROUP}" "${OTS_DATA_DIR}"

echo "==> Step 9: Installing FreeBSD RC service script..."
RC_DEST="/usr/local/etc/rc.d/opentakserver"
cat << 'RCEOF' > "${RC_DEST}"
#!/bin/sh
#
# PROVIDE: opentakserver
# REQUIRE: LOGIN postgresql rabbitmq
# KEYWORD: shutdown
#

. /etc/rc.subr

name="opentakserver"
rcvar="opentakserver_enable"

load_rc_config $name

: ${opentakserver_enable:="NO"}
: ${opentakserver_user:="ots"}
: ${opentakserver_group:="ots"}
: ${opentakserver_dir:="/var/db/ots"}
: ${opentakserver_venv:="/usr/local/share/ots/venv"}
: ${opentakserver_logdir:="/var/log/ots"}

start_cmd="opentakserver_start"
stop_cmd="opentakserver_stop"
status_cmd="opentakserver_status"
restart_cmd="opentakserver_restart"

pidfile_api="/var/run/ots_api.pid"
pidfile_cot="/var/run/ots_cot.pid"
pidfile_eud="/var/run/ots_eud.pid"

export OTS_DATA_FOLDER="${opentakserver_dir}"
export PATH="${opentakserver_venv}/bin:${PATH}"

opentakserver_start() {
    echo "Starting OpenTAKServer services..."
    mkdir -p "${opentakserver_logdir}" "${opentakserver_dir}"
    chown -R ${opentakserver_user}:${opentakserver_group} "${opentakserver_logdir}" "${opentakserver_dir}"

    /usr/sbin/daemon -f -p "${pidfile_api}" -u "${opentakserver_user}" \
        -o "${opentakserver_logdir}/api.log" -e "${opentakserver_logdir}/api.err" \
        ${opentakserver_venv}/bin/opentakserver

    /usr/sbin/daemon -f -p "${pidfile_cot}" -u "${opentakserver_user}" \
        -o "${opentakserver_logdir}/cot_parser.log" -e "${opentakserver_logdir}/cot_parser.err" \
        ${opentakserver_venv}/bin/cot_parser

    if [ -f "${opentakserver_dir}/ca/ca.pem" ]; then
        /usr/sbin/daemon -f -p "${pidfile_eud}" -u "${opentakserver_user}" \
            -o "${opentakserver_logdir}/eud_handler_ssl.log" -e "${opentakserver_logdir}/eud_handler_ssl.err" \
            ${opentakserver_venv}/bin/eud_handler --ssl
    fi
    echo "OpenTAKServer started."
}

opentakserver_stop() {
    echo "Stopping OpenTAKServer services..."
    for pidf in "${pidfile_eud}" "${pidfile_cot}" "${pidfile_api}"; do
        if [ -f "${pidf}" ]; then
            pid=$(cat "${pidf}")
            if [ -n "${pid}" ] && kill -0 "${pid}" 2>/dev/null; then
                kill -TERM "${pid}" 2>/dev/null || true
            fi
            rm -f "${pidf}"
        fi
    done
    pkill -u "${opentakserver_user}" -f "opentakserver|cot_parser|eud_handler" 2>/dev/null || true
    echo "OpenTAKServer stopped."
}

opentakserver_status() {
    running=0
    for svc in "API:${pidfile_api}" "CoT:${pidfile_cot}" "EUD_SSL:${pidfile_eud}"; do
        sname="${svc%%:*}"
        pidf="${svc##*:}"
        if [ -f "${pidf}" ] && kill -0 "$(cat "${pidf}")" 2>/dev/null; then
            echo "${sname} is running (PID $(cat "${pidf}"))."
            running=$((running + 1))
        else
            echo "${sname} is not running."
        fi
    done
    [ ${running} -gt 0 ] || return 1
}

opentakserver_restart() {
    opentakserver_stop
    sleep 2
    opentakserver_start
}

run_rc_command "$1"
RCEOF

chmod 755 "${RC_DEST}"

echo "==> Step 10: Configuring FreeBSD nginx..."
mkdir -p /usr/local/etc/nginx/conf.d

cat << 'NGINXEOF' > /usr/local/etc/nginx/conf.d/opentakserver.conf
server {
    listen 8080 default_server;
    listen [::]:8080 default_server;
    server_name _;

    root /usr/local/www/opentakserver;
    index index.html index.htm;
    client_max_body_size 100M;

    location /Marti {
        proxy_pass http://127.0.0.1:8081;
        proxy_http_version 1.1;
        proxy_set_header Host $http_host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /api {
        proxy_pass http://127.0.0.1:8081;
        proxy_http_version 1.1;
        proxy_set_header Host $http_host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /socket.io {
        proxy_pass http://127.0.0.1:8081/socket.io;
        proxy_http_version 1.1;
        proxy_buffering off;
        proxy_set_header Host $http_host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header Upgrade "";
        proxy_set_header Connection "";
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
NGINXEOF

# Ensure main nginx.conf includes conf.d
if ! grep -q "include.*conf.d/\*\.conf" /usr/local/etc/nginx/nginx.conf 2>/dev/null; then
    cat << 'MAINNGINX' > /usr/local/etc/nginx/nginx.conf
worker_processes 1;
events {
    worker_connections 1024;
}
http {
    include mime.types;
    default_type application/octet-stream;
    sendfile on;
    keepalive_timeout 65;
    include /usr/local/etc/nginx/conf.d/*.conf;
}
MAINNGINX
fi

echo "==> Step 11: Enabling and starting OpenTAKServer services..."
sysrc opentakserver_enable="YES"
sysrc nginx_enable="YES"

service opentakserver restart || service opentakserver start
service nginx restart || service nginx start

echo ""
echo "============================================================"
echo "  OpenTAKServer FreeBSD Native / Jail installation complete!"
echo "============================================================"
echo ""
echo "  Web UI (HTTP):          http://<YOUR-JAIL-IP>:8080"
echo "  SSL CoT Streaming:      <YOUR-JAIL-IP>:8089"
echo "  Certificate Enrollment: https://<YOUR-JAIL-IP>:8446"
echo ""
echo "  Config File:            ${CONFIG_FILE}"
echo "  Logs:                   ${OTS_LOG_DIR}/"
echo ""
echo "  Service Management:"
echo "    service opentakserver status"
echo "    service opentakserver restart"
echo "    service nginx restart"
echo "============================================================"
