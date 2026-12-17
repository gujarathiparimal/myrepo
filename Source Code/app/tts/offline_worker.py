"""Tiny helper program that speaks one sentence with the offline Windows voices.

It is run as a SEPARATE process by `offline_tts.py`:
    python -m app.tts.offline_worker <voice_index> <output.wav>     (the text comes in through stdin)

Why a separate process? `pyttsx3` can freeze when it is started twice inside one
long-running program (we saw this on Windows). A fresh process per sentence cannot
freeze the web server, and a timeout can stop it if it does hang.
"""

import sys

import pyttsx3


def main() -> None:
    voice_index = int(sys.argv[1])
    output_path = sys.argv[2]
    text = sys.stdin.read()

    engine = pyttsx3.init()
    voices = engine.getProperty("voices")
    engine.setProperty("voice", voices[voice_index % len(voices)].id)  # % keeps the index valid
    engine.save_to_file(text, output_path)
    engine.runAndWait()


if __name__ == "__main__":
    main()
