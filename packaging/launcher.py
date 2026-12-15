import os
import sys

if getattr(sys, "frozen", False) and not os.environ.get("SSL_CERT_FILE"):
    try:
        import certifi

        os.environ["SSL_CERT_FILE"] = certifi.where()
    except Exception:  # noqa: BLE001
        pass

from cv_maker.app import main

raise SystemExit(main())
