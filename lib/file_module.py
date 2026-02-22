import json
import logging
from pathlib import Path
from typing import Union, BinaryIO, TextIO, Dict, Any

module_logger = logging.getLogger('discord_scanner.file_module')


def load_audio_file(audio_wav_path_or_file: Union[str, Path, BinaryIO]) -> bytes:
    """
    Load WAV content as bytes from:
      - filesystem path (str/Path), or
      - binary file-like object

    Always seeks to byte 0 before reading when possible.
    """
    # File-like object branch
    if hasattr(audio_wav_path_or_file, "read"):
        f = audio_wav_path_or_file
        if hasattr(f, "seek"):
            f.seek(0)
        data = f.read()
        if not isinstance(data, (bytes, bytearray)):
            raise TypeError("File-like object did not return bytes.")
        return bytes(data)

    # Path branch
    path = Path(audio_wav_path_or_file)

    if not path.exists():
        raise FileNotFoundError(f"WAV file not found: {path}")
    if not path.is_file():
        raise ValueError(f"Path is not a file: {path}")
    if path.suffix.lower() != ".wav":
        raise ValueError(f"Expected a .wav file, got: {path.suffix}")

    with path.open("rb") as f:
        f.seek(0)
        data = f.read()

    if not data:
        raise ValueError(f"WAV file is empty: {path}")

    return data


def load_call_json(json_path_or_file: Union[str, Path, TextIO]) -> Dict[str, Any]:
    """
    Load call metadata JSON into a dict from:
      - filesystem path (str/Path), or
      - text file-like object

    Ensures stream starts at 0 when possible.
    Raises exceptions to be handled by caller.
    """
    # File-like object branch
    if hasattr(json_path_or_file, "read"):
        f = json_path_or_file
        if hasattr(f, "seek"):
            f.seek(0)
        data = json.load(f)

        if not isinstance(data, dict):
            raise ValueError("Call metadata JSON must be a top-level object (dict).")

        return data

    # Path branch
    path = Path(json_path_or_file)

    if not path.exists():
        raise FileNotFoundError(f"Call metadata file not found: {path}")
    if not path.is_file():
        raise ValueError(f"Path is not a file: {path}")
    if path.suffix.lower() != ".json":
        raise ValueError(f"Expected a .json file, got: {path.suffix}")

    with path.open("r", encoding="utf-8") as f:
        f.seek(0)
        data = json.load(f)

    if not isinstance(data, dict):
        raise ValueError("Call metadata JSON must be a top-level object (dict).")

    return data
