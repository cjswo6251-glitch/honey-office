#!/usr/bin/env python3
"""영상 업로드 전 자동 점검 (Honey 컴퍼니 · 운영총괄 #774-2)

피클이 눈과 귀로 하던 점검을 한 번에 돌려서, 업로드 보고에 붙일 한 줄을 만들어요.
필요한 것: Python 3.8 이상, ffmpeg·ffprobe (추가 설치할 파이썬 패키지 없음).

쓰는 법:
  python video_check.py 쇼츠.mp4            # 쇼츠 (1080×1920, 30~45초)
  python video_check.py --long 롱폼.mp4     # 롱폼 (1920×1080, 길이 제한 없음)
  python video_check.py a.mp4 b.mp4         # 여러 개를 한 번에

점검 항목:
  ① 첫 2초 안에 소리 시작   ② 마지막 4초 음량이 -45dB보다 큼(끝 카드 배경음 유지)
  ③ 화면 크기               ④ 길이(쇼츠만 30~45초)
  ⑤ 통합 음량 -14 LUFS 근처(±1 LU, 측정값 표시)

모두 통과하면 종료 코드 0, 하나라도 어긋나면 1, 파일을 못 읽으면 2.
"""
import argparse
import json
import re
import subprocess
import sys

SOUND_START_MAX = 2.0      # ① 초
TAIL_SECONDS = 4.0         # ② 마지막 몇 초
TAIL_MIN_DB = -45.0        # ② 이보다 커야 함
SILENCE_DB = -50           # 이보다 작으면 '소리 없음'으로 봄
TARGET_LUFS = -14.0        # ⑤
LUFS_TOLERANCE = 1.0       # ⑤ ±
SHORTS = {"size": (1080, 1920), "dur": (30.0, 45.0)}
LONG = {"size": (1920, 1080), "dur": None}


def run(args):
    p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def probe(path):
    code, out, err = run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type,width,height:format=duration",
                          "-of", "json", path])
    if code != 0:
        raise RuntimeError((err.strip().splitlines() or ["ffprobe 실패"])[-1])
    info = json.loads(out)
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    has_audio = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
    dur = float(info.get("format", {}).get("duration") or 0)
    if not video:
        raise RuntimeError("영상 트랙이 없어요")
    return int(video["width"]), int(video["height"]), dur, has_audio


def sound_start(path):
    """처음으로 소리가 나는 시각(초). 처음부터 소리가 있으면 0."""
    _, _, err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn",
                     "-af", f"silencedetect=noise={SILENCE_DB}dB:d=0.1", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start:\s*(-?[\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*(-?[\d.]+)", err)]
    if not starts or starts[0] > 0.05:
        return 0.0
    if not ends:
        return None  # 끝까지 소리 없음
    return max(ends[0], 0.0)


def tail_db(path, dur):
    seek = max(dur - TAIL_SECONDS, 0)
    _, _, err = run(["ffmpeg", "-hide_banner", "-nostats", "-ss", f"{seek:.3f}", "-i", path,
                     "-vn", "-af", "volumedetect", "-f", "null", "-"])
    m = re.search(r"mean_volume:\s*(-?[\d.]+|-inf) dB", err)
    if not m or m.group(1) == "-inf":
        return float("-inf")
    return float(m.group(1))


def loudness(path):
    _, _, err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn",
                     "-af", "ebur128=peak=true", "-f", "null", "-"])
    summary = err[err.rfind("Summary:"):] if "Summary:" in err else err
    i = re.search(r"I:\s*(-?[\d.]+|-inf) LUFS", summary)
    tp = re.search(r"Peak:\s*(-?[\d.]+|-inf) dBFS", summary)
    val = lambda m: None if not m or m.group(1) == "-inf" else float(m.group(1))
    return val(i), val(tp)


def check(path, long_form=False):
    spec = LONG if long_form else SHORTS
    w, h, dur, has_audio = probe(path)
    items = []  # (통과?, 짧은 글)

    if has_audio:
        st = sound_start(path)
        if st is None:
            items.append((False, "소리 없음"))
        else:
            items.append((st <= SOUND_START_MAX, f"소리 시작 {st:.1f}초"))
        tdb = tail_db(path, dur)
        tail_txt = "끝 4초 무음" if tdb == float("-inf") else f"끝 4초 {tdb:.0f}dB"
        items.append((tdb > TAIL_MIN_DB, tail_txt))
    else:
        items.append((False, "오디오 트랙 없음"))
        items.append((False, "끝 4초 확인 불가"))

    ew, eh = spec["size"]
    items.append(((w, h) == (ew, eh), f"{w}×{h}" + ("" if (w, h) == (ew, eh) else f"(기준 {ew}×{eh})")))

    if spec["dur"]:
        lo, hi = spec["dur"]
        items.append((lo <= dur <= hi, f"{dur:.1f}초" + ("" if lo <= dur <= hi else f"(기준 {lo:.0f}~{hi:.0f}초)")))
    else:
        m, s = divmod(dur, 60)
        items.append((True, f"{int(m)}분 {s:.1f}초"))

    if has_audio:
        lufs, tp = loudness(path)
        if lufs is None:
            items.append((False, "음량 측정 불가"))
        else:
            ok = abs(lufs - TARGET_LUFS) <= LUFS_TOLERANCE
            txt = f"{lufs:.1f} LUFS" + ("" if ok else f"(기준 {TARGET_LUFS:.0f}±{LUFS_TOLERANCE:.0f})")
            items.append((ok, txt + (f" · 피크 {tp:.1f}dBFS" if tp is not None else "")))
    else:
        items.append((False, "음량 측정 불가"))

    passed = sum(1 for ok, _ in items if ok)
    head = f"통과 {passed}/{len(items)}" if passed == len(items) else f"어긋남 {len(items) - passed}건"
    body = " · ".join(t if ok else f"❌{t}" for ok, t in items)
    kind = "롱폼" if long_form else "쇼츠"
    return passed == len(items), f"[영상 점검 · {kind}] {head} · {body}"


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="영상 업로드 전 자동 점검")
    ap.add_argument("files", nargs="+", help="점검할 영상 파일")
    ap.add_argument("--long", action="store_true", help="롱폼(1920×1080, 길이 제한 없음)")
    a = ap.parse_args()
    code = 0
    for f in a.files:
        prefix = f"{f}: " if len(a.files) > 1 else ""
        try:
            ok, line = check(f, a.long)
            print(prefix + line)
            if not ok:
                code = max(code, 1)
        except FileNotFoundError:
            print(prefix + "[영상 점검] ffmpeg·ffprobe를 찾지 못했어요. 설치돼 있는지 확인해 주세요.")
            code = 2
        except Exception as e:  # 파일 문제
            print(prefix + f"[영상 점검] 파일을 읽지 못했어요: {e}")
            code = 2
    sys.exit(code)


if __name__ == "__main__":
    main()
