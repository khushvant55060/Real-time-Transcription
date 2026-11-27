"""Wrap raw PCM16 mono audio in a WAV header. The bytes are not stored."""

import struct

from app.domain import PCM_BYTES_PER_SAMPLE, SAMPLE_RATE_HZ


def pcm_to_wav(pcm: bytes, sample_rate: int = SAMPLE_RATE_HZ) -> bytes:
    """Return a WAV file for 16-bit mono PCM."""
    data_length = len(pcm)
    byte_rate = sample_rate * PCM_BYTES_PER_SAMPLE
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_length,
        b"WAVE",
        b"fmt ",
        16,
        1,
        1,
        sample_rate,
        byte_rate,
        PCM_BYTES_PER_SAMPLE,
        16,
        b"data",
        data_length,
    )
    return header + pcm
