# Transcriber

A terminal UI for transcribing audio and video files using [faster-whisper](https://github.com/SYSTRAN/faster-whisper).

![Transcriber TUI](screenshots/tui.png)

## Features

- Transcribe audio and video files locally — no API key needed
- GPU acceleration (CUDA) with automatic CPU fallback
- Export transcripts as SRT, VTT, or TXT
- Models downloaded once and cached in `./models`

## Requirements

- Python 3.11+
- Conda environment recommended

## Installation

```bash
pip install -r requirements.txt
```

**CUDA users** — if GPU acceleration isn't working, install the CUDA-enabled ctranslate2:

```bash
pip install ctranslate2 --index-url https://pypi.nvidia.com
```

If you have CUDA 13+ installed, you may also need the CUDA 12 cublas library:

```bash
conda install -c nvidia libcublas=12.9.1.4
```

## Usage

```bash
python main.py
```

Or pass a file directly:

```bash
python main.py path/to/file.mp4
```

## Supported Formats

**Audio:** mp3, wav, flac, m4a, aac, ogg, opus, wma  
**Video:** mp4, mkv, avi, mov, webm, ts, flv, wmv, m4v

## Models

| Model | Speed | Quality |
|-------|-------|---------|
| large-v3 | Slow | Best |
| large-v3-turbo | Fast | Good |
