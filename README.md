# Multi-Clicker Pro

A premium, high-performance mouse & keyboard autoclicker desktop application for Windows.

## Features

*   **🖱️ Mouse Autoclicker**: Adjustable intervals, left/right/middle click support, single or double clicks, and fixed coordinate clicking via an overlay tool.
*   **⌨️ Keyboard Autoclicker**: Easily record any key to automate repetitive keystrokes at custom intervals.
*   **⚡ Simultaneous Execution**: Run both mouse and keyboard clickers concurrently on independent threads.
*   **🔑 Global Hotkeys**: Start and stop clickers using customizable global hotkeys (default: F6 for Mouse, F7 for Keyboard, F8 for Both).
*   **🎨 Glassmorphism UI**: Beautiful, dark-themed UI built with CustomTkinter, featuring logarithmic sliders and live CPS/KPS readouts.
*   **🚀 Ultra-Fast**: Powered by the Win32 API (`SendInput`) via `ctypes` for sub-millisecond precision and minimal CPU overhead.

## Installation

### Standalone Executable
You can download the pre-compiled standalone executable from the `dist/` directory or the Releases page (if available). Simply run `autoclicker.exe`. No installation required!

### From Source
1. Clone the repository:
   ```bash
   git clone https://github.com/LikeSquid6984/Multi-Clicker-Pro.git
   cd Multi-Clicker-Pro
   ```
2. Install dependencies:
   ```bash
   pip install customtkinter pynput
   ```
3. Run the application:
   ```bash
   python autoclicker.py
   ```

## Compiling to EXE
To build the standalone executable yourself, you can use PyInstaller:
```bash
pip install pyinstaller
# Find your customtkinter package path
pip show customtkinter
# Build with PyInstaller (replace the path below with your actual customtkinter path)
pyinstaller --noconfirm --onefile --windowed --add-data "C:/path/to/site-packages/customtkinter;customtkinter/" autoclicker.py
```

## License
MIT License
