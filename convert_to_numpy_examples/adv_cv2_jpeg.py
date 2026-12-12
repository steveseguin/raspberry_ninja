import argparse
import threading
import time
import socket
from http.server import BaseHTTPRequestHandler, HTTPServer
from multiprocessing import shared_memory
from multiprocessing.resource_tracker import unregister
from socketserver import ThreadingMixIn

import numpy as np
try:
    import cv2
except ImportError:
    cv2 = None
    from io import BytesIO
    from PIL import Image


# One immutable JPEG per update. All connected viewers can read the same frame.
updated = threading.Condition()
jpeg = None


def read_shared_memory():
    global jpeg
    shm = None
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as trigger_socket:
        try:
            trigger_socket.bind(("127.0.0.1", 12345))
            shm = shared_memory.SharedMemory(name="psm_raspininja_streamid")
            unregister(shm._name, 'shared_memory')
            frame_buffer = np.ndarray(shm.size, dtype=np.uint8, buffer=shm.buf)
            while True:
                trigger_socket.recv(1024)
                frame = frame_buffer.copy()
                # Width and height use base 255. NumPy 2 would overflow uint8.
                w_hi, w_lo, h_hi, h_lo = frame[:4].tolist()
                width, height = w_hi * 255 + w_lo, h_hi * 255 + h_lo
                end = 5 + width * height * 3
                if not width or not height or end > frame.size:
                    continue
                pixels = frame[5:end].reshape((height, width, 3))
                if cv2 is not None:
                    ok, encoded = cv2.imencode('.jpeg', pixels)
                    if not ok:
                        continue
                    data = encoded.tobytes()
                else:
                    with BytesIO() as output:
                        Image.fromarray(pixels[:, :, ::-1]).save(output, format="JPEG")
                        data = output.getvalue()
                with updated:
                    jpeg = data
                    updated.notify_all()
        except Exception as exc:
            print(exc)
        finally:
            if shm is not None:
                shm.close()
    return True


class myHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        if not self.path.split("?", 1)[0].endswith(".mjpg"):
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b'<html><body><img src="vdoninja.mjpg" width="640" height="360"></body></html>')
            return

        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=jpgboundary")
        self.end_headers()
        previous = None
        try:
            while True:
                with updated:
                    updated.wait_for(lambda last=previous: jpeg is not last)
                    previous = jpeg
                self.wfile.write(b"--jpgboundary\r\nContent-Type: image/jpeg\r\n")
                self.wfile.write(f"Content-Length: {len(previous)}\r\n\r\n".encode("ascii"))
                self.wfile.write(previous)
                self.wfile.write(b"\r\n")
        except ConnectionError:
            return


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Preview Raspberry Ninja shared video frames as MJPEG.")
    parser.add_argument("--host", default="", help="HTTP bind address (default: all interfaces)")
    parser.add_argument("--port", type=int, default=81, help="HTTP port (default: 81)")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    try:
        server = ThreadedHTTPServer((args.host, args.port), myHandler)
    except OSError as exc:
        parser.error(f"Cannot start MJPEG preview: {exc}. Try --host 127.0.0.1 --port 8081")
    with server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            while read_shared_memory():
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
