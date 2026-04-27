import argparse

from app import TranscriberApp


def main() -> None:
    parser = argparse.ArgumentParser(
        description="TUI transcriber powered by faster-whisper."
    )
    parser.add_argument(
        "file",
        nargs="?",
        default=None,
        help="Path to an audio or video file to transcribe",
    )
    args = parser.parse_args()
    TranscriberApp(initial_file=args.file).run()


if __name__ == "__main__":
    main()
