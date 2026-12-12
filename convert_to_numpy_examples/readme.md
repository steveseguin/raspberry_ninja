# Read VDO.Ninja video with NumPy and OpenCV

Use `--framebuffer` to read the latest video frame from another Python program on the same computer. The examples use BGR pixels, so you can pass them straight to OpenCV. [Watch the walkthrough](https://www.youtube.com/watch?v=LGaruUjb8dg).

## Receive a stream

[Install Raspberry Ninja](../QUICK_START.md), then install NumPy in the Python environment that runs `publish.py`. On Raspberry Pi OS or Ubuntu with system Python, use `sudo apt install python3-numpy`.

Start the sender. From the Raspberry Ninja directory on the receiver, replace `STREAM_ID` with the sender's stream ID.

```bash
python3 publish.py --framebuffer STREAM_ID --noaudio
```

If the sender uses a custom password, add `--password 'YOUR_PASSWORD'`. Start with H.264 or VP8 at 640x360. Keep the source at or below 1920x1080 to fit the shared buffer.

## Read frames in Python

Once the receiver gets video, open a second terminal in the same directory.

```bash
python3 convert_to_numpy_examples/basic_recv.py
```

Look for the frame shape, frame counter and first pixel. In [basic_recv.py](basic_recv.py), replace the `print` line with your processing code. The array shape is `(height, width, 3)`. For Pillow, convert BGR to RGB with `frame_array[:, :, ::-1]`.

The shared memory block is named `psm_raspininja_streamid`. Use one framebuffer receiver per computer. The first five bytes hold two bytes each for width and height, then a frame counter. Convert the bytes to Python integers before multiplying by 255, as in the example. New frames replace old ones, so a slow reader can skip frames.

## Preview MJPEG in a browser

Install OpenCV or Pillow for JPEG encoding. On Raspberry Pi OS or Ubuntu, `sudo apt install python3-pil` provides Pillow. With the receiver running, start [adv_cv2_jpeg.py](adv_cv2_jpeg.py).

```bash
python3 convert_to_numpy_examples/adv_cv2_jpeg.py --host 127.0.0.1 --port 8081
```

Open `http://127.0.0.1:8081/` or use `http://127.0.0.1:8081/vdoninja.mjpg` directly. To watch from another device, set `--host` to the receiver's network address and use that address in the URL. Without options the example listens on all interfaces at port 81 without a login. Use a trusted network.

If the shared memory block is missing, wait for the first video frame before starting the reader. If you restart the receiver, restart the reader too. For HDMI playback, use [`--view`](../docs/operations-guide.md#run-a-receiver).

[Other integrations](../docs/integrations.md) · [Troubleshooting](../docs/troubleshooting.md)
