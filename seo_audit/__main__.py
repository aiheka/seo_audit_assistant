import logging
import os

from .api import create_app

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    port = int(os.environ.get("PORT", 5000))
    print(f"SEO Audit running at http://127.0.0.1:{port}")
    create_app().run(host="127.0.0.1", port=port, threaded=True)
