"""Exporta as falas guardadas como conjunto de dados para o lab/ (ADR 0002 e 0006).

    python -m knowledge.export --data /data/kb --out /data/kb/export/2026-12-10

Gera <out>/wav/<id>.wav (16 kHz, mono) e <out>/manifesto.csv (formato em docs/avaliacao/DADOS.md):
  - texto: melhor referência disponível (a editada, se houver; senão a bruta);
  - texto_bruto: saída do STT;
  - ref_status: "editado" (você mudou o texto antes de organizar) ou "bruto" (sem revisão);
  - sessao: nota a que a fala pertence (ou a data), para separar dev/test por sessão;
  - split: vazio de propósito; a divisão e a conferência da referência (ouvindo o áudio)
    são feitas no lab/, conforme docs/avaliacao/PROTOCOLO_ASR.md.
"""

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

from knowledge.db import connect

SR = 16000
COLUMNS = [
    "id", "dataset", "split", "speaker", "wav", "texto", "dur_s", "sr_orig",
    "texto_bruto", "ref_status", "sessao", "origem", "stt_model", "stt_seconds",
]  # fmt: skip


def decode_to_wav(src: Path, dst: Path) -> tuple[float, int]:
    """Decodifica qualquer áudio que o PyAV leia para WAV PCM 16 bits, 16 kHz, mono."""
    import wave

    import av

    with av.open(str(src)) as container:
        stream = container.streams.audio[0]
        sr_orig = stream.rate or 0
        resampler = av.AudioResampler(format="s16", layout="mono", rate=SR)
        parts = []
        for frame in container.decode(stream):
            for out in resampler.resample(frame):
                parts.append(out.to_ndarray().reshape(-1))
        for out in resampler.resample(None):
            parts.append(out.to_ndarray().reshape(-1))
    pcm = np.concatenate(parts).astype(np.int16) if parts else np.zeros(0, np.int16)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return len(pcm) / SR, sr_orig


def export(data_dir: Path, out_dir: Path, include_all: bool = False) -> int:
    conn = connect(data_dir / "knowledge.db")
    sql = "SELECT * FROM utterances WHERE audio_path IS NOT NULL"
    if not include_all:
        sql += " AND keep_for_training = 1"
    rows = conn.execute(sql + " ORDER BY created_at").fetchall()
    out_dir.mkdir(parents=True, exist_ok=True)
    written = 0
    with open(out_dir / "manifesto.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for r in rows:
            src = data_dir / r["audio_path"]
            if not src.is_file():
                print(f"aviso: áudio ausente para {r['id']}: {src}", file=sys.stderr)
                continue
            wav = out_dir / "wav" / f"{r['id']}.wav"
            dur, sr_orig = decode_to_wav(src, wav)
            reviewed = r["reviewed_text"]
            edited = reviewed is not None and reviewed.strip() != r["raw_text"].strip()
            writer.writerow(
                {
                    "id": f"voice2prompt/{r['id']}",
                    "dataset": "voice2prompt",
                    "split": "",
                    "speaker": "eu",
                    "wav": wav.relative_to(out_dir).as_posix(),
                    "texto": reviewed if edited else r["raw_text"],
                    "dur_s": round(dur, 3),
                    "sr_orig": sr_orig,
                    "texto_bruto": r["raw_text"],
                    "ref_status": "editado" if edited else "bruto",
                    "sessao": r["record_id"] or r["created_at"][:10],
                    "origem": r["source"],
                    "stt_model": r["stt_model"],
                    "stt_seconds": r["stt_seconds"],
                }
            )
            written += 1
    return written


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=Path("/data/kb"), help="pasta com knowledge.db e audio/")
    ap.add_argument("--out", type=Path, required=True, help="pasta de saída")
    ap.add_argument("--todas", action="store_true", help="inclui falas marcadas para não treinar")
    a = ap.parse_args(argv)
    n = export(a.data, a.out, a.todas)
    print(f"{n} falas exportadas para {a.out}")


if __name__ == "__main__":
    main()
