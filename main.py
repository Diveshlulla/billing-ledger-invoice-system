import os
import socket
import subprocess
import tempfile
import threading
import time
import webbrowser

from werkzeug.serving import make_server

from web_app import create_app


def find_free_port():
    # bind to port 0 so the OS assigns any available port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def find_browser_exe():
    # check common Edge and Chrome install paths on Windows
    paths = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for path in paths:
        if os.path.exists(path):
            return path
    return None


def main():
    app = create_app()
    port = find_free_port()
    server = make_server("127.0.0.1", port, app, threaded=True)

    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    app_url = f"http://127.0.0.1:{port}/"

    # give the local server a moment to start accepting connections
    for _ in range(30):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.05)

    browser_path = find_browser_exe()
    if browser_path:
        with tempfile.TemporaryDirectory(prefix="ankita_traders_ui_") as temp_profile:
            proc = subprocess.Popen(
                [
                    browser_path,
                    f"--app={app_url}",
                    "--window-size=1280,840",
                    f"--user-data-dir={temp_profile}",
                    "--no-first-run",
                    "--no-default-browser-check",
                ]
            )
            try:
                proc.wait()
            except KeyboardInterrupt:
                proc.terminate()
    else:
        # fallback to default browser if neither Edge nor Chrome is found
        webbrowser.open(app_url)
        try:
            while server_thread.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass

    server.shutdown()


if __name__ == "__main__":
    main()
