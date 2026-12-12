import multiprocessing
import numpy as np
import time
from multiprocessing import shared_memory
from multiprocessing.resource_tracker import unregister

def receiver_process(shm_name):
    shm = shared_memory.SharedMemory(name=shm_name)
    frame_buffer = np.ndarray(shm.size, dtype=np.uint8, buffer=shm.buf)
    unregister(shm._name, 'shared_memory') # https://forums.raspberrypi.com/viewtopic.php?t=340441#p2039792
    last_frame = -1
    try:
        while True:
            if frame_buffer[4] == last_frame:
                time.sleep(1/60)
                continue
            frame_array = frame_buffer.copy()
            # Convert bytes to Python ints before arithmetic (NumPy 2 keeps uint8).
            w_hi, w_lo, h_hi, h_lo, frame = frame_array[:5].tolist()
            width = w_hi * 255 + w_lo
            height = h_hi * 255 + h_lo
            if not width or not height or width * height * 3 > frame_array.size - 5:
                time.sleep(1/60)
                continue
            last_frame = frame

            frame_array = frame_array[5:5+width*height*3].reshape((height,width,3))
            print(np.shape(frame_array),frame, frame_array[0, 0, :])

            time.sleep(1/60)
    finally:
        shm.close()

if __name__ == "__main__":
    shm_name = "psm_raspininja_streamid"
    
    receiver = multiprocessing.Process(target=receiver_process, args=(shm_name,))
    receiver.start()
    receiver.join()
