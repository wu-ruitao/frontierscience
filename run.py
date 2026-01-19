"""
Run the FrontierScience Benchmark Evaluation Server
"""
import os
import webbrowser
import threading
import time
from app import app
from config import HOST, PORT, DEBUG


def open_browser():
    """Open browser after server starts"""
    time.sleep(1.5)
    webbrowser.open(f'http://localhost:{PORT}')


if __name__ == '__main__':
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║                   FrontierScience Benchmark                  ║
║              AI Evaluation Platform for Physics              ║
╠══════════════════════════════════════════════════════════════╣
║  Server starting at: http://localhost:{PORT}                    ║
║  Press Ctrl+C to stop the server                             ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    # Open browser automatically
    running_on_render = os.getenv('RENDER') or os.getenv('RENDER_EXTERNAL_URL')
    if not DEBUG and not running_on_render:
        threading.Thread(target=open_browser, daemon=True).start()
    
    app.run(host=HOST, port=PORT, debug=DEBUG)
