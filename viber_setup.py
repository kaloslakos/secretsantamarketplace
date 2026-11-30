"""One-off helper: find your Viber user id and register the webhook.

Usage:
    python viber_setup.py info                              # list channel members + ids
    python viber_setup.py webhook https://YOUR-APP/webhook  # register the webhook

Requires the VIBER_AUTH_TOKEN environment variable.
"""
import json
import os
import sys

import requests

API = "https://chatapi.viber.com/pa"


def call(endpoint, body):
    token = os.environ.get("VIBER_AUTH_TOKEN")
    if not token:
        sys.exit("Set VIBER_AUTH_TOKEN first.")
    resp = requests.post(f"{API}/{endpoint}", headers={"X-Viber-Auth-Token": token}, json=body, timeout=15)
    return resp.json()


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "info":
        data = call("get_account_info", {})
        if data.get("status") != 0:
            sys.exit(f"Error: {data}")
        print(f"Channel: {data.get('name')}\n")
        for m in data.get("members", []):
            print(f"{m.get('role', '?'):11} {m.get('name', '?'):25} id = {m.get('id')}")
        print("\nCopy the id next to YOUR name (role admin/superadmin) into VIBER_FROM_ID.")
    elif len(sys.argv) == 3 and sys.argv[1] == "webhook":
        print(json.dumps(call("set_webhook", {"url": sys.argv[2]}), indent=2, ensure_ascii=False))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
