#!/usr/bin/env bash
# مفتاحُ AES لهذه التجربة: يُفكّ بالمفتاح الخاصّ في الدلو، ولا يُطبع.
set -euo pipefail
umask 077
pip install -q boto3==1.43.123
python3 - <<'PY'
import json, os, boto3
c = json.loads(os.environ["R2_CREDENTIALS_JSON"])
s = boto3.client("s3", endpoint_url=c["endpoint"], aws_access_key_id=c["accessKeyId"], aws_secret_access_key=c["secretAccessKey"])
s.download_file(c["bucket"], os.environ["KEYNAME"], os.path.join(os.environ["RUNNER_TEMP"], "k.pem"))
PY
openssl pkeyutl -decrypt -inkey "$RUNNER_TEMP/k.pem" -pkeyopt rsa_padding_mode:oaep -pkeyopt rsa_oaep_md:sha256 -in ops/wide/key.bin.enc -out "$RUNNER_TEMP/aes.key"
rm -f "$RUNNER_TEMP/k.pem"
