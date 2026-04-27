import os
from pathlib import Path

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import (
    Button,
    Footer,
    Header,
    Input,
    Label,
    ProgressBar,
    RichLog,
    Select,
)
from textual import work

from audio import AUDIO_EXTENSIONS, VIDEO_EXTENSIONS, get_audio_path

SUPPORTED_EXTENSIONS = AUDIO_EXTENSIONS | VIDEO_EXTENSIONS

MODELS = [("large-v3 (best)", "large-v3"), ("large-v3-turbo (fast)", "large-v3-turbo")]
LANGUAGES = [
    ("Auto-detect", "auto"),
    ("English", "en"),
    ("Spanish", "es"),
    ("French", "fr"),
    ("German", "de"),
    ("Italian", "it"),
    ("Portuguese", "pt"),
    ("Japanese", "ja"),
    ("Chinese", "zh"),
    ("Korean", "ko"),
    ("Russian", "ru"),
    ("Arabic", "ar"),
    ("Hindi", "hi"),
]
EXPORT_FORMATS = [("SRT", "srt"), ("TXT", "txt"), ("VTT", "vtt")]


def _seconds_to_hms(t: float) -> tuple[int, int, int, int]:
    t = max(0.0, t)
    total_ms = round(t * 1000)
    ms = total_ms % 1000
    total_s = total_ms // 1000
    s = total_s % 60
    total_m = total_s // 60
    m = total_m % 60
    h = total_m // 60
    return h, m, s, ms


def _fmt_time(t: float) -> str:
    h, m, s, ms = _seconds_to_hms(t)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def format_txt(segments: list) -> str:
    return "\n".join(seg.text.strip() for seg in segments)


def format_srt(segments: list) -> str:
    lines = []
    for seg in segments:
        h0, m0, s0, ms0 = _seconds_to_hms(seg.start)
        h1, m1, s1, ms1 = _seconds_to_hms(seg.end)
        lines.append(str(seg.index + 1))
        lines.append(
            f"{h0:02d}:{m0:02d}:{s0:02d},{ms0:03d} --> {h1:02d}:{m1:02d}:{s1:02d},{ms1:03d}"
        )
        lines.append(seg.text.strip())
        lines.append("")
    return "\n".join(lines)


def format_vtt(segments: list) -> str:
    lines = ["WEBVTT", ""]
    for seg in segments:
        h0, m0, s0, ms0 = _seconds_to_hms(seg.start)
        h1, m1, s1, ms1 = _seconds_to_hms(seg.end)
        lines.append(
            f"{h0:02d}:{m0:02d}:{s0:02d}.{ms0:03d} --> {h1:02d}:{m1:02d}:{s1:02d}.{ms1:03d}"
        )
        lines.append(seg.text.strip())
        lines.append("")
    return "\n".join(lines)


class TranscriberApp(App):
    TITLE = "Transcriber"
    CSS = """
Screen {
    layout: vertical;
}

#toolbar {
    height: auto;
    padding: 0 1;
    background: $panel;
}

#row1 {
    height: 3;
    layout: horizontal;
}

#row2 {
    height: 3;
    layout: horizontal;
}

#file_input {
    width: 1fr;
}

#btn_transcribe {
    width: 16;
}

#model_select {
    width: 1fr;
}

#lang_select {
    width: 1fr;
}

#export_select {
    width: 20;
}

#btn_export {
    width: 12;
}

#progress {
    height: 1;
    margin: 0 1;
    display: none;
}

#progress.active {
    display: block;
}

#transcript_log {
    height: 1fr;
    border: solid $primary;
    padding: 0 1;
    margin: 0 1 0 1;
}

#status_bar {
    height: 1;
    background: $panel;
    padding: 0 1;
    color: $text-muted;
}
"""

    BINDINGS = [
        ("ctrl+q", "quit", "Quit"),
        ("ctrl+e", "export", "Export"),
        ("ctrl+o", "focus_input", "Open"),
    ]

    def __init__(self, initial_file: str | None = None) -> None:
        super().__init__()
        self._initial_file = initial_file
        self._model = None
        self._model_name: str = ""
        self._device: str = "cpu"
        self._compute_type: str = "int8"
        self._segments: list = []
        self._input_file: str = ""

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="toolbar"):
            with Horizontal(id="row1"):
                yield Input(
                    placeholder="Path to audio or video file...",
                    id="file_input",
                )
                yield Button("Transcribe", id="btn_transcribe", variant="primary")
            with Horizontal(id="row2"):
                yield Select(
                    options=MODELS,
                    value="large-v3",
                    id="model_select",
                    allow_blank=False,
                )
                yield Select(
                    options=LANGUAGES,
                    value="auto",
                    id="lang_select",
                    allow_blank=False,
                )
                yield Select(
                    options=EXPORT_FORMATS,
                    value="srt",
                    id="export_select",
                    allow_blank=False,
                )
                yield Button("Export", id="btn_export", variant="default")
        yield ProgressBar(id="progress", show_eta=False)
        yield RichLog(id="transcript_log", highlight=True, markup=True, wrap=True)
        yield Label("Ready", id="status_bar")
        yield Footer()

    def on_mount(self) -> None:
        from transcriber import get_device
        self._device, self._compute_type = get_device()
        self._update_device_label(self._device, self._compute_type)

        if self._initial_file:
            self.query_one("#file_input", Input).value = self._initial_file

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn_transcribe":
            self._start_transcription()
        elif event.button.id == "btn_export":
            self.export_results()

    def action_export(self) -> None:
        self.export_results()

    def action_focus_input(self) -> None:
        self.query_one("#file_input", Input).focus()

    @work(thread=True)
    def _start_transcription(self) -> None:
        from transcriber import Segment, load_model, transcribe_stream
        file_path = self.query_one("#file_input", Input).value.strip()
        model_name = self.query_one("#model_select", Select).value
        language = self.query_one("#lang_select", Select).value

        if not file_path:
            self.call_from_thread(self._set_status, "[red]No file path entered.[/red]")
            return

        if not Path(file_path).exists():
            self.call_from_thread(
                self._set_status, f"[red]File not found: {file_path}[/red]"
            )
            return

        suffix = Path(file_path).suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            self.call_from_thread(
                self._set_status,
                f"[red]Unsupported file type: {suffix}[/red]",
            )
            return

        self._input_file = file_path
        self.call_from_thread(self._prepare_ui)

        audio_path: str = ""
        needs_cleanup = False
        error: Exception | None = None
        segments: list[Segment] = []

        try:
            self.call_from_thread(self._set_status, "Extracting audio...")
            audio_path, needs_cleanup = get_audio_path(file_path)

            if self._model is None or self._model_name != model_name:
                self.call_from_thread(
                    self._set_status,
                    f"Loading model [bold]{model_name}[/bold] (may download on first run)...",
                )
                self._model, actual_device, actual_compute = load_model(model_name, self._device, self._compute_type)
                self._model_name = model_name
                if actual_device != self._device:
                    self._device, self._compute_type = actual_device, actual_compute
                    self.call_from_thread(self._update_device_label, actual_device, actual_compute, fallback=True)

            self.call_from_thread(self._set_status, "Transcribing...")
            segments = transcribe_stream(
                self._model,
                audio_path,
                language,
                self._on_segment_cb,
            )

        except Exception as exc:
            error = exc
        finally:
            if needs_cleanup and audio_path and Path(audio_path).exists():
                try:
                    os.unlink(audio_path)
                except OSError:
                    pass

        self.call_from_thread(self._transcription_done, segments, error)

    def _on_segment_cb(self, segment) -> None:
        self.call_from_thread(self._append_segment, segment)

    def _prepare_ui(self) -> None:
        log = self.query_one("#transcript_log", RichLog)
        log.clear()
        self._segments = []
        progress = self.query_one("#progress", ProgressBar)
        progress.add_class("active")
        self.query_one("#btn_transcribe", Button).disabled = True

    def _append_segment(self, segment) -> None:
        self._segments.append(segment)
        log = self.query_one("#transcript_log", RichLog)
        start = _fmt_time(segment.start)
        end = _fmt_time(segment.end)
        log.write(f"[dim]\\[{start} → {end}][/dim]  {segment.text.strip()}")
        self._set_status(f"Transcribing... {len(self._segments)} segments")

    def _transcription_done(self, segments: list, error: Exception | None) -> None:
        self.query_one("#progress", ProgressBar).remove_class("active")
        self.query_one("#btn_transcribe", Button).disabled = False

        if error is not None:
            self.notify(str(error), title="Error", severity="error", timeout=10)
            self._set_status(f"[red]Error: {error}[/red]")
        else:
            self._set_status(f"Done — {len(segments)} segments")

    def _update_device_label(self, device: str, compute_type: str, fallback: bool = False) -> None:
        label = f"CPU: {compute_type}"
        if device == "cuda":
            label = f"GPU: CUDA {compute_type}"
        if fallback:
            label += " [yellow](CUDA unavailable, fell back to CPU)[/yellow]"
        self.sub_title = label

    def _set_status(self, message: str) -> None:
        self.query_one("#status_bar", Label).update(message)

    def export_results(self) -> None:
        if not self._segments:
            self.notify("Nothing to export — transcribe a file first.", severity="warning")
            return

        fmt = self.query_one("#export_select", Select).value
        if fmt == "txt":
            content = format_txt(self._segments)
        elif fmt == "srt":
            content = format_srt(self._segments)
        else:
            content = format_vtt(self._segments)

        base = Path(self._input_file).stem if self._input_file else "transcript"
        out_path = Path(self._input_file).parent / f"{base}.{fmt}" if self._input_file else Path(f"{base}.{fmt}")

        try:
            out_path.write_text(content, encoding="utf-8")
            self.notify(f"Saved: {out_path}", title="Exported", timeout=5)
        except OSError as exc:
            self.notify(str(exc), title="Export Error", severity="error", timeout=8)
