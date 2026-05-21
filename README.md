# SDR Explorer

A professional, easy-to-use Graphical User Interface (GUI) for the RTL-SDR v.3, designed for FM radio listening and frequency spectrum scanning.

## Features
- **FM Radio Receiver:** Listen to wide-band FM signals with live audio playback.
- **Fine-Tuning:** Precision adjustment (+/- 0.01 MHz) with real-time process updates.
- **Frequency Scanner:** Visualize the signal spectrum across custom frequency ranges.
- **Pre-set Bands:** Quick access to Broadcast FM, Airband, and Weather radio.
- **Gain & Volume Control:** Advanced signal management for weak or strong signals.
- **Thread-Safe Architecture:** Optimized for stability during rapid tuning and scanning.

## Author
**nelhorr** for **IO**

## Version Information
- **Version:** 1.0.0
- **Build:** Stable
- **Date Published:** May 21, 2026

## Requirements
- RTL-SDR v.3 Dongle
- `librtlsdr` (provides `rtl_fm` and `rtl_power`)
- `sox` (optional, for CLI playback)
- Python 3.9+
- Python Libraries: `numpy`, `matplotlib`, `pyrtlsdr`, `sounddevice`

## Installation & Usage
1. Ensure your RTL-SDR is connected.
2. Run the provided launcher:
   ```bash
   ./run_sdr.sh
   ```

## License
Open source for educational and hobbyist use by nelhorr (IO).
