"""인코딩 사고 재발 방지용 가드 헬퍼.

배경: 한국어 Windows 의 PowerShell `Get-Content`/`Set-Content` 가
UTF-8 파일을 cp949 로 잘못 read-then-write 하면 한글 1062자가 ASCII '?'
로 손실되는 round-trip 사고가 발생한 적이 있음 (trading_engine.py 손상 사고).

권장 사용:

    from tests.tools.encoding_guard import safe_write_text

    # 한글 포��� .py 편집 시 항상 사용
    safe_write_text(path, new_content)

또는 CLI 검증:

    python -m tests.tools.encoding_guard <file_path>      # 한글 글자 수 출력
    python -m tests.tools.encoding_guard <path> <min>     # min 미만이면 exit 1
"""
from __future__ import annotations

import re
import sys
import tempfile
import os
from pathlib import Path
from typing import Optional


HANGUL_RE = re.compile(r'[가-힣]')


def count_hangul(text: str) -> int:
    """문자열의 한글 음절 개수."""
    return len(HANGUL_RE.findall(text))


def safe_write_text(
    path: str | Path,
    content: str,
    *,
    min_hangul_ratio: float = 0.95,
    encoding: str = 'utf-8',
    newline: str = '\n',
) -> None:
    """한글 보존을 검증하면서 atomic write.

    기존 파일의 한글 수 대비 새 내용의 한글 수가 ``min_hangul_ratio`` 미만이면
    RuntimeError 를 던져 round-trip 손상을 즉시 탐지한다.

    - 새 파일을 만드는 경우 (기존 파일 부재) 검증 skip.
    - atomic write: tempfile + os.replace 로 중간 상태 노출 방지.
    """
    p = Path(path)
    if p.exists():
        try:
            old = p.read_text(encoding=encoding)
            old_hangul = count_hangul(old)
            new_hangul = count_hangul(content)
            if old_hangul >= 100 and new_hangul < old_hangul * min_hangul_ratio:
                raise RuntimeError(
                    f"한글 손실 감지: {p}\n"
                    f"  before={old_hangul} → after={new_hangul} "
                    f"(threshold={min_hangul_ratio:.0%})\n"
                    f"  PowerShell Get-Content/Set-Content 사용 여부를 점검하세요."
                )
        except UnicodeDecodeError:
            # 기존 파일이 이미 UTF-8 이 아니면 그냥 덮어씀
            pass

    # atomic write
    tmp_fd, tmp_path = tempfile.mkstemp(
        dir=str(p.parent), prefix=p.name + '.', suffix='.tmp'
    )
    try:
        with os.fdopen(tmp_fd, 'w', encoding=encoding, newline=newline) as f:
            f.write(content)
        os.replace(tmp_path, p)
    except Exception:
        # 임시 파일 정리
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def cli(argv: Optional[list] = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if not args:
        print(__doc__)
        return 0
    target = Path(args[0])
    if not target.exists():
        print(f"파일 없음: {target}")
        return 2
    text = target.read_text(encoding='utf-8')
    n = count_hangul(text)
    print(f"{target}: {n} Hangul chars ({len(text)} total chars)")
    if len(args) >= 2:
        threshold = int(args[1])
        if n < threshold:
            print(f"FAIL: {n} < {threshold}")
            return 1
    return 0


if __name__ == '__main__':
    sys.exit(cli())

