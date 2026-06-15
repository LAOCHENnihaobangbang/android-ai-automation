"""v0.9.0: TTS placeholder generator — silence/beep audio aligned to voiceover plan."""

import subprocess
from pathlib import Path

# Find ffmpeg
_FFMPEG = None
for _c in ["ffmpeg", str(Path(__file__).resolve().parent.parent.parent.parent.parent / "backend" / "ffmpeg.exe")]:
    try:
        subprocess.run([_c, "-version"], capture_output=True, timeout=5)
        _FFMPEG = _c; break
    except (FileNotFoundError, subprocess.TimeoutExpired):
        continue


def generate_tts_placeholder(
    voiceover_plan: dict,
    output_path: Path,
    speed: float = 1.0,
    sample_rate: int = 44100,
    tone_hz: int = 440,
) -> Path:
    """Generate a silence-with-beep placeholder audio matching the voiceover plan timing.

    The output is a WAV file with:
    - Silence for the full estimated duration
    - Short beeps at each voiceover pause point to mark section boundaries
    - Warning sentences get a lower-frequency beep (220Hz) for distinction

    Returns the path to the generated placeholder.
    """
    if not _FFMPEG:
        output_path.write_bytes(b"")
        return output_path

    estimated_dur = voiceover_plan.get("estimated_duration", 0)
    pause_points = voiceover_plan.get("pause_points", [])
    warning_sentence = voiceover_plan.get("warning_sentence", "")

    # Build filter graph: silence + beep markers at pause points
    # Start with silence of full duration
    silence_dur = estimated_dur / speed

    # Generate a base silence audio
    subprocess.run([
        _FFMPEG, "-y",
        "-f", "lavfi", "-i", f"anullsrc=r={sample_rate}:cl=mono",
        "-t", str(silence_dur),
        str(output_path.with_suffix(".wav")),
    ], capture_output=True, timeout=30)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Generate a simple beep concatenation: silence + beep at each pause
    if pause_points:
        concat_inputs = []
        filter_parts = []
        prev_end = 0.0

        for i, pp in enumerate(pause_points):
            pause_start = pp.get("cumulative_secs", prev_end)
            dur = pause_start - prev_end
            if dur > 0.01:
                concat_inputs.append(f"-t {dur:.3f} -f lavfi -i anullsrc=r={sample_rate}:cl=mono")
                filter_parts.append(f"[{i*2}:a]")

            # Beep: 0.1s tone
            beep_freq = 220 if any(w in pp.get("text", "") for w in ["不能", "不适合", "辨证", "注意"]) else tone_hz
            concat_inputs.append(f"-t 0.1 -f lavfi -i sine=frequency={beep_freq}:duration=0.1")
            filter_parts.append(f"[{i*2+1}:a]")
            prev_end = pause_start

        # Remaining silence
        if prev_end < silence_dur:
            concat_inputs.append(f"-t {silence_dur - prev_end:.3f} -f lavfi -i anullsrc=r={sample_rate}:cl=mono")
            filter_parts.append(f"[{len(pause_points)*2}:a]")

        concat_filter = "".join(filter_parts) + f"concat=n={len(filter_parts)}:v=0:a=1[out]"

        cmd = [_FFMPEG, "-y"] + sum([x.split() for x in concat_inputs], []) + [
            "-filter_complex", concat_filter,
            "-map", "[out]",
            "-c:a", "libmp3lame", "-b:a", "64k",
            str(output_path),
        ]
        subprocess.run(cmd, capture_output=True, timeout=60)
    else:
        # Simple silence file
        subprocess.run([
            _FFMPEG, "-y",
            "-f", "lavfi", "-i", f"anullsrc=r={sample_rate}:cl=mono",
            "-t", str(silence_dur),
            "-c:a", "libmp3lame", "-b:a", "64k",
            str(output_path),
        ], capture_output=True, timeout=30)

    return output_path if output_path.exists() else output_path.with_suffix(".wav")
