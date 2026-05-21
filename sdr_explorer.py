import tkinter as tk
from tkinter import ttk, messagebox
import subprocess
import threading
import os
import signal
import numpy as np
import sounddevice as sd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import csv
import time

class SDRExplorer:
    def __init__(self, root):
        self.root = root
        self.root.title("Gemini SDR Explorer")
        self.root.geometry("900x800")
        
        self.audio_process = None
        self.audio_thread = None
        self.is_listening = False
        self.volume = 1.0
        self.gain = "auto"
        
        # Threading and synchronization
        self.process_lock = threading.Lock()
        self.restart_queued = False
        self.last_tune_time = 0
        
        self.setup_ui()
        
    def setup_ui(self):
        # Create Notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(expand=True, fill='both', padx=10, pady=10)
        
        # Tab 1: FM Radio
        self.radio_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.radio_tab, text="FM Radio")
        self.setup_radio_tab()
        
        # Tab 2: Frequency Scanner
        self.scanner_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.scanner_tab, text="Frequency Scanner")
        self.setup_scanner_tab()
        
        # Tab 3: Help & Education
        self.help_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.help_tab, text="Guide")
        self.setup_help_tab()
        
        # Status Bar
        self.status_var = tk.StringVar(value="Ready")
        self.status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    def setup_radio_tab(self):
        frame = ttk.LabelFrame(self.radio_tab, text="FM Receiver Controls")
        frame.pack(padx=20, pady=20, fill='x')
        
        # Frequency Entry & Buttons
        freq_frame = ttk.Frame(frame)
        freq_frame.pack(pady=10)
        
        ttk.Label(freq_frame, text="Frequency (MHz):").pack(side=tk.LEFT, padx=5)
        self.freq_var = tk.StringVar(value="90.1")
        self.freq_entry = ttk.Entry(freq_frame, textvariable=self.freq_var, width=10)
        self.freq_entry.pack(side=tk.LEFT, padx=5)
        self.freq_entry.bind("<Return>", lambda e: self.apply_tuning())
        
        ttk.Button(freq_frame, text="Tune", command=self.apply_tuning).pack(side=tk.LEFT, padx=5)
        
        # Fine Tuning Buttons
        fine_frame = ttk.Frame(frame)
        fine_frame.pack(pady=5)
        
        ttk.Button(fine_frame, text="-1.0", command=lambda: self.step_freq(-1.0)).pack(side=tk.LEFT, padx=2)
        ttk.Button(fine_frame, text="-0.1", command=lambda: self.step_freq(-0.1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(fine_frame, text="-0.01", command=lambda: self.step_freq(-0.01)).pack(side=tk.LEFT, padx=2)
        ttk.Button(fine_frame, text="+0.01", command=lambda: self.step_freq(0.01)).pack(side=tk.LEFT, padx=2)
        ttk.Button(fine_frame, text="+0.1", command=lambda: self.step_freq(0.1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(fine_frame, text="+1.0", command=lambda: self.step_freq(1.0)).pack(side=tk.LEFT, padx=2)
        
        # Frequency Slider
        slider_frame = ttk.Frame(frame)
        slider_frame.pack(fill='x', padx=20, pady=10)
        
        ttk.Label(slider_frame, text="88.0").pack(side=tk.LEFT)
        self.freq_slider = ttk.Scale(slider_frame, from_=88.0, to=108.0, orient=tk.HORIZONTAL, 
                                     command=self.on_slider_change)
        self.freq_slider.set(90.1)
        self.freq_slider.pack(side=tk.LEFT, fill='x', expand=True, padx=5)
        ttk.Label(slider_frame, text="108.0").pack(side=tk.LEFT)
        
        # Controls (Listen, Volume, Gain)
        ctrl_frame = ttk.Frame(frame)
        ctrl_frame.pack(pady=10)
        
        self.listen_btn = ttk.Button(ctrl_frame, text="Start Listening", command=self.toggle_listen)
        self.listen_btn.pack(side=tk.LEFT, padx=10)
        
        ttk.Label(ctrl_frame, text="Volume:").pack(side=tk.LEFT, padx=5)
        self.vol_slider = ttk.Scale(ctrl_frame, from_=0.0, to=2.0, orient=tk.HORIZONTAL, value=1.0, 
                                    command=self.on_vol_change)
        self.vol_slider.pack(side=tk.LEFT, padx=5)
        
        ttk.Label(ctrl_frame, text="Gain:").pack(side=tk.LEFT, padx=5)
        self.gain_var = tk.StringVar(value="auto")
        self.gain_combo = ttk.Combobox(ctrl_frame, textvariable=self.gain_var, values=["auto", "0", "10", "20", "30", "40", "49"], width=6)
        self.gain_combo.pack(side=tk.LEFT, padx=5)
        self.gain_combo.bind("<<ComboboxSelected>>", lambda e: self.apply_tuning())

        # Presets
        preset_frame = ttk.LabelFrame(self.radio_tab, text="Common Stations / Presets")
        preset_frame.pack(padx=20, pady=10, fill='x')
        
        presets = [
            ("FM Radio", 88.0, 108.0),
            ("Airband", 118.0, 137.0),
            ("Weather", 162.4, 162.55)
        ]
        
        for i, (name, fmin, fmax) in enumerate(presets):
            btn = ttk.Button(preset_frame, text=f"Go to {name}", command=lambda f=fmin: self.set_band(f))
            btn.grid(row=0, column=i, padx=5, pady=5)

    def setup_scanner_tab(self):
        ctrl_frame = ttk.Frame(self.scanner_tab)
        ctrl_frame.pack(side=tk.TOP, fill='x', padx=10, pady=10)
        
        ttk.Label(ctrl_frame, text="Start (MHz):").pack(side=tk.LEFT, padx=5)
        self.scan_start = tk.StringVar(value="88")
        ttk.Entry(ctrl_frame, textvariable=self.scan_start, width=6).pack(side=tk.LEFT, padx=5)
        
        ttk.Label(ctrl_frame, text="End (MHz):").pack(side=tk.LEFT, padx=5)
        self.scan_end = tk.StringVar(value="108")
        ttk.Entry(ctrl_frame, textvariable=self.scan_end, width=6).pack(side=tk.LEFT, padx=5)
        
        self.scan_btn = ttk.Button(ctrl_frame, text="Start Scan", command=self.run_scan)
        self.scan_btn.pack(side=tk.LEFT, padx=20)
        
        # Plot area
        self.fig, self.ax = plt.subplots(figsize=(8, 4))
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.scanner_tab)
        self.canvas.get_tk_widget().pack(fill='both', expand=True, padx=10, pady=10)
        self.ax.set_title("Frequency Spectrum")
        self.ax.set_xlabel("Frequency (MHz)")
        self.ax.set_ylabel("Power (dB)")

    def setup_help_tab(self):
        text_area = tk.Text(self.help_tab, wrap='word', padx=10, pady=10)
        text_area.pack(fill='both', expand=True)
        
        guide = """How to use SDR Explorer (v3 - Stability Fix):

1. Tuning:
   - Use slider or buttons.
   - The tool now handles rapid clicks more safely by using an asynchronous restart thread.
   - If you click too fast, it will wait a tiny moment to ensure the SDR device is ready for the next command.

2. Crash Prevention:
   - I've added a 'Process Lock' to prevent the app from freezing if you tune rapidly.
   - The UI thread no longer waits for the SDR process to close, which was causing the 'halt'.

3. Troubleshooting:
   - If audio stops completely, click 'Stop' then 'Start' again.
   - Ensure no other SDR software is running at the same time.

Have fun!
"""
        text_area.insert('1.0', guide)
        text_area.config(state='disabled')

    def set_band(self, freq):
        self.freq_var.set(str(freq))
        self.freq_slider.set(freq)
        self.apply_tuning()

    def step_freq(self, delta):
        try:
            current = float(self.freq_var.get())
            new_freq = round(current + delta, 3)
            self.freq_var.set(str(new_freq))
            self.freq_slider.set(new_freq)
            self.apply_tuning()
        except: pass

    def on_slider_change(self, val):
        val = round(float(val), 2)
        self.freq_var.set(str(val))

    def on_vol_change(self, val):
        self.volume = float(val)

    def apply_tuning(self):
        if self.is_listening:
            now = time.time()
            # Debounce: don't restart more than once every 200ms
            if now - self.last_tune_time < 0.2:
                if not self.restart_queued:
                    self.restart_queued = True
                    self.root.after(200, self.apply_tuning)
                return
            
            self.last_tune_time = now
            self.restart_queued = False
            
            # Restart in a background thread to keep UI alive
            threading.Thread(target=self._async_restart, daemon=True).start()

    def _async_restart(self):
        with self.process_lock:
            self._stop_process()
            self._start_process()

    def toggle_listen(self):
        if self.is_listening:
            self.is_listening = False
            threading.Thread(target=self.stop_listening, daemon=True).start()
        else:
            self.start_listening()

    def start_listening(self):
        try:
            freq = float(self.freq_var.get())
        except ValueError:
            messagebox.showerror("Error", "Invalid frequency")
            return
            
        self.status_var.set(f"Tuning to {freq} MHz...")
        self.is_listening = True
        self.listen_btn.config(text="Stop Listening")
        
        threading.Thread(target=self._async_start_full, daemon=True).start()

    def _async_start_full(self):
        with self.process_lock:
            self._start_process()
        
        # Start playback thread if not active
        if self.audio_thread is None or not self.audio_thread.is_alive():
            self.audio_thread = threading.Thread(target=self.audio_playback_loop, daemon=True)
            self.audio_thread.start()

    def _start_process(self):
        try:
            freq = float(self.freq_var.get())
            gain_val = self.gain_var.get()
            gain_args = ["-g", gain_val] if gain_val != "auto" else []
            
            cmd = ["rtl_fm", "-M", "wbfm", "-f", f"{freq}M", "-s", "200k", "-r", "48k"] + gain_args
            self.audio_process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except Exception as e:
            print(f"Process start error: {e}")

    def _stop_process(self):
        if self.audio_process:
            try:
                self.audio_process.terminate()
                # Use a timeout to avoid hanging if the process is stubborn
                try:
                    self.audio_process.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    self.audio_process.kill()
            except: pass
            self.audio_process = None

    def stop_listening(self):
        self.is_listening = False
        with self.process_lock:
            self._stop_process()
        self.root.after(0, lambda: self.listen_btn.config(text="Start Listening"))
        self.root.after(0, lambda: self.status_var.set("Ready"))

    def audio_playback_loop(self):
        sample_rate = 48000
        channels = 1
        chunk_size = 1024
        
        try:
            with sd.RawOutputStream(samplerate=sample_rate, blocksize=chunk_size, 
                                 channels=channels, dtype='int16') as stream:
                while self.is_listening:
                    proc = None
                    with self.process_lock:
                        proc = self.audio_process
                        
                    if not proc:
                        time.sleep(0.05)
                        continue
                        
                    try:
                        data = proc.stdout.read(chunk_size * 2)
                    except:
                        data = None
                        
                    if not data:
                        time.sleep(0.05)
                        continue
                    
                    # Apply software volume
                    if self.volume != 1.0:
                        try:
                            audio_data = np.frombuffer(data, dtype=np.int16).astype(np.float32)
                            audio_data *= self.volume
                            audio_data = np.clip(audio_data, -32768, 32767).astype(np.int16)
                            data = audio_data.tobytes()
                        except: pass
                        
                    try:
                        stream.write(data)
                    except: pass
        except Exception as e:
            print(f"Audio playback thread error: {e}")
        finally:
            self.is_listening = False

    def run_scan(self):
        start = self.scan_start.get()
        end = self.scan_end.get()
        
        self.scan_btn.config(state='disabled')
        self.status_var.set(f"Scanning {start}MHz to {end}MHz...")
        
        def do_scan():
            csv_file = "scan_results.csv"
            cmd = ["rtl_power", "-f", f"{start}M:{end}M:100k", "-i", "1s", "-e", "5s", csv_file]
            try:
                subprocess.run(cmd, check=True)
                self.plot_results(csv_file)
                self.status_var.set("Scan complete")
            except Exception as e:
                messagebox.showerror("Scan Error", str(e))
                self.status_var.set("Scan failed")
            finally:
                self.root.after(0, lambda: self.scan_btn.config(state='normal'))
                if os.path.exists(csv_file):
                    os.remove(csv_file)
        
        threading.Thread(target=do_scan, daemon=True).start()

    def plot_results(self, csv_file):
        freqs = []
        powers = []
        
        try:
            with open(csv_file, 'r') as f:
                reader = csv.reader(f)
                for row in reader:
                    if len(row) < 6: continue
                    f_start = float(row[2])
                    f_end = float(row[3])
                    f_step = float(row[4])
                    samples = [float(x) for x in row[6:]]
                    
                    for i, p in enumerate(samples):
                        freqs.append((f_start + i * f_step) / 1e6)
                        powers.append(p)
            
            # Sort data
            data = sorted(zip(freqs, powers))
            if not data: return
            freqs, powers = zip(*data)
            
            self.ax.clear()
            self.ax.plot(freqs, powers)
            self.ax.set_title(f"Spectrum Scan ({self.scan_start.get()} - {self.scan_end.get()} MHz)")
            self.ax.set_xlabel("Frequency (MHz)")
            self.ax.set_ylabel("Power (dB)")
            self.ax.grid(True)
            self.canvas.draw()
            
        except Exception as e:
            print(f"Plotting error: {e}")

if __name__ == "__main__":
    root = tk.Tk()
    app = SDRExplorer(root)
    
    def on_closing():
        app.is_listening = False
        # Give threads a moment to finish
        root.destroy()
        
    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()
