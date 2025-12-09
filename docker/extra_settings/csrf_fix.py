import os
import json

_env_val = os.environ.get("DD_CSRF_TRUSTED_ORIGINS")
if _env_val:
    origins = None
    try:
        if isinstance(_env_val, str):
            parsed = json.loads(_env_val)
            origins = parsed
    except Exception:
        origins = None
    if origins is None:
        if isinstance(_env_val, str) and _env_val.strip().startswith("[") and _env_val.strip().endswith("]"):
            try:
                origins = json.loads(_env_val.replace("'", '"'))
            except Exception:
                origins = [_env_val.strip()]
        else:
            origins = [_env_val.strip()]
    if isinstance(origins, list) and len(origins) == 1 and isinstance(origins[0], str):
        inner = origins[0].strip()
        if inner.startswith("[") and inner.endswith("]"):
            try:
                origins = json.loads(inner)
            except Exception:
                pass
    final = []
    for o in origins:
        if isinstance(o, str):
            o = o.strip()
            if o and not o.startswith("http"):
                o = "https://" + o
            final.append(o)
    if final:
        CSRF_TRUSTED_ORIGINS = final
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
ALLOWED_HOSTS = os.environ.get("DD_ALLOWED_HOSTS", "defectdojo.omidiyanto.local").split(",")

