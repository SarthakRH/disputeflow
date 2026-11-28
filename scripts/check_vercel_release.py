"""Read-only smoke checks. Run with `vercel env run -e production -- ...`."""
import json
import os
import sys

import httpx


def main():
    print(json.dumps({key: os.getenv(key) for key in (
        "APP_ENV", "DEMO_MODE", "ALLOW_HEURISTIC_MODEL", "GITHUB_OWNER", "GITHUB_REPO"
    )}))
    if len(sys.argv) < 2:
        return
    base = sys.argv[1].rstrip("/")
    with httpx.Client(base_url=base, timeout=60) as client:
        for path in ("/health/live", "/health/ready"):
            response = client.get(path)
            print(path, response.status_code, response.json())
        response = client.get("/disputes")
        print("unauthenticated /disputes", response.status_code)
        if response.status_code not in (401, 403):
            raise RuntimeError("Backend access control smoke check failed")
        headers = {"X-API-Key": os.environ["API_KEY"].strip()}
        for path in ("/model/status", "/github/status", "/disputes"):
            response = client.get(path, headers=headers)
            print("authenticated", path, response.status_code)
            response.raise_for_status()
            if path == "/model/status":
                print(json.dumps(response.json()))


if __name__ == "__main__":
    main()
