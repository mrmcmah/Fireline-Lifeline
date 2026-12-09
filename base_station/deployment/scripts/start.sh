#!/bin/bash
# Author: 9M2PJU - https://hamradio.my

# One-shot init before supervisor starts: config, DB migrations, CA.
set -euo pipefail

export OTS_DATA_FOLDER="${OTS_DATA_FOLDER:-/data/ots}"
CONFIG_FILE="${OTS_DATA_FOLDER}/config.yml"
mkdir -p "${OTS_DATA_FOLDER}"

echo "Generating config.yml..."
python3 << 'PYEOF'
import os, yaml, secrets, string

config = {}
for key, value in os.environ.items():
    if key.startswith("OTS_") or key in ("SQLALCHEMY_DATABASE_URI", "DEBUG", "SECRET_KEY", "SECURITY_PASSWORD_SALT"):
        if value.lower() == "true":
            value = True
        elif value.lower() == "false":
            value = False
        else:
            try:
                value = int(value)
            except ValueError:
                try:
                    value = float(value)
                except ValueError:
                    pass
        config[key] = value

config.setdefault("OTS_RABBITMQ_SERVER_ADDRESS", "rabbitmq")
config.setdefault("OTS_RABBITMQ_USERNAME", "ots")
config.setdefault("OTS_RABBITMQ_PASSWORD", "ots")
config.setdefault("OTS_CA_PASSWORD", "atakatak")
config.setdefault("OTS_MEDIAMTX_ENABLE", False)
config.setdefault("OTS_DATA_FOLDER", "/data/ots")

config_file = os.environ.get("OTS_DATA_FOLDER", "/data/ots") + "/config.yml"
os.makedirs(os.path.dirname(config_file), exist_ok=True)

# Keep existing secrets: regenerating them invalidates every password hash and session.
existing = {}
if os.path.exists(config_file):
    with open(config_file) as f:
        existing = yaml.safe_load(f) or {}
for key in ("OTS_SECRET_KEY", "OTS_SECURITY_PASSWORD_SALT",
            "SECRET_KEY", "SECURITY_PASSWORD_SALT"):
    if not config.get(key) and existing.get(key):
        config[key] = existing[key]
if not config.get("OTS_SECRET_KEY"):
    config["OTS_SECRET_KEY"] = secrets.token_hex(32)
if not config.get("OTS_SECURITY_PASSWORD_SALT"):
    config["OTS_SECURITY_PASSWORD_SALT"] = secrets.token_hex(16)

# Flask reads the unprefixed keys, which otherwise default to a new random value each start.
config["SECRET_KEY"] = config["OTS_SECRET_KEY"]
config["SECURITY_PASSWORD_SALT"] = config["OTS_SECURITY_PASSWORD_SALT"]

with open(config_file, "w") as f:
    yaml.dump(config, f, default_flow_style=False)
print(f"Config written to {config_file}")

# Make OTS's Socket.IO broker URL use the RabbitMQ credentials.
try:
    import opentakserver.app as ots_app
    import opentakserver.cot_parser.cot_parser as ots_cot
    for mod in (ots_app, ots_cot):
        file_path = getattr(mod, "__file__", None)
        if file_path and os.path.exists(file_path):
            with open(file_path, "r") as f:
                c = f.read()
            c_new = c.replace(
                'message_queue="amqp://" + app.config.get("OTS_RABBITMQ_SERVER_ADDRESS"),',
                'message_queue=f"amqp://{__import__(\'urllib.parse\').parse.quote_plus(str(app.config.get(\'OTS_RABBITMQ_USERNAME\', \'guest\')))}:{__import__(\'urllib.parse\').parse.quote_plus(str(app.config.get(\'OTS_RABBITMQ_PASSWORD\', \'guest\')))}@{app.config.get(\'OTS_RABBITMQ_SERVER_ADDRESS\', \'127.0.0.1\')}",'
            ).replace(
                'sio = SocketIO(message_queue="amqp://" + app.config.get("OTS_RABBITMQ_SERVER_ADDRESS"))',
                'sio = SocketIO(message_queue=f"amqp://{__import__(\'urllib.parse\').parse.quote_plus(str(app.config.get(\'OTS_RABBITMQ_USERNAME\', \'guest\')))}:{__import__(\'urllib.parse\').parse.quote_plus(str(app.config.get(\'OTS_RABBITMQ_PASSWORD\', \'guest\')))}@{app.config.get(\'OTS_RABBITMQ_SERVER_ADDRESS\', \'127.0.0.1\')}")'
            )
            if c != c_new:
                with open(file_path, "w") as f:
                    f.write(c_new)
                print(f"Patched RabbitMQ credentials in {file_path}")
except Exception as e:
    print(f"Note: RabbitMQ Socket.IO patch check: {e}")
PYEOF

echo "Running DB migrations..."
cd /data/ots
python3 -c "
from opentakserver.app import create_app
app = create_app(cli=False)
print('Migrations complete')
" 2>&1 || echo "Migration warning (will retry at runtime)"

if [ ! -f "${OTS_DATA_FOLDER}/ca/ca.pem" ]; then
  echo "Generating CA certs..."
  python3 -c "
import os, sys
from opentakserver.defaultconfig import DefaultConfig
from opentakserver.certificate_authority import CertificateAuthority
import logging, yaml

data_folder = os.environ.get('OTS_DATA_FOLDER', '/data/ots')

config_file = os.path.join(data_folder, 'config.yml')
config = {}
if os.path.exists(config_file):
    with open(config_file) as f:
        config = yaml.safe_load(f) or {}

class App:
    config = DefaultConfig.__dict__.copy()
    config.update(config)
    config['OTS_CA_FOLDER'] = os.path.join(config.get('OTS_DATA_FOLDER', data_folder), 'ca')
    def __init__(self):
        for k, v in self.config.items():
            if k.isupper():
                setattr(self, k, v)

app = App()
ca = CertificateAuthority(logging.getLogger(), app)
ca.create_ca()
print('CA created successfully')
" 2>&1 || echo "CA generation will happen at runtime"
else
  echo "CA certs already exist."
fi

echo "Init complete."
