# Raspberry Ninja on Windows with Ubuntu in WSL

Use WSL to [record remote streams](../../docs/recording-guide.md) or [process video frames](../../docs/integrations.md#numpy-and-opencv). Camera, audio and display access depend on the devices available inside Linux.

### Install Windows Subsystem for Linux

https://learn.microsoft.com/en-us/windows/wsl/install

The basic idea of how to install WSL is to open up the Windows Powershell and enter something like:

```
wsl --install
wsl --install -d Ubuntu
```
<img width="383" alt="image" src="https://github.com/steveseguin/raspberry_ninja/assets/2575698/c4075955-8f7f-4f7f-87a8-07cff9c8463f">

There might also be graphical installers for Ubuntu for Windows these days, perhaps already installed on your computer, ready to go.

Anyways, once Ubuntu is installed, you'd open that. You might be able to just search in Windows for and run `wsl` to open it.

From that Linux command prompt shell, you'd install and use Raspberry Ninja. Pretty nifty!

### Install Raspberry Ninja inside Ubuntu

Run the [standard runtime install](../../QUICK_START.md#1-install) in the Ubuntu (WSL) shell, not in PowerShell or a native Windows Python environment. Use Ubuntu’s system `python3` so it can find the `python3-gi` bindings installed by the script. You do not need `pip --break-system-packages`.

```bash
cd ~
curl -fL https://raw.githubusercontent.com/steveseguin/raspberry_ninja/main/install.sh -o install-raspberry-ninja.sh && \
  bash install-raspberry-ninja.sh --non-interactive --runtime-only --skip-system-upgrade && \
  cd ~/raspberry_ninja && \
  python3 publish.py --test
```

Continue only if the installer reports success. Open the printed viewer link in your browser to check the test stream. The test pattern does not require a camera; it does not verify USB camera access or hardware encoding in WSL.

Using a camera on WSL is a bit more tricky, but running `gst-inspect-1.0 | grep "src"` will give you a sense of what media sources you have available to you. It could be possible to pipe encoded video data into Raspberry.Ninja via OBS Studio for example, however specifying the video meta data (caps) and getting the piping setup right is then needed.  This process needs to be documented.

If wishing to record a remote video to disk, without decoding it first, you can use:

```
python3 publish.py --record STREAMIDHERE123
```
You can then access the saved recording in File Explorer here at `\\wsl$`, and navigate to the raspberry_ninja folder as needed:

ie, for me, username `vdo`, it would be here: `\\wsl.localhost\Ubuntu\home\vdo\raspberry_ninja\STREAMIDHERE123.mkv`

