"""将 Google 风格的 Python 文档字符串适配为 Doxygen 格式。"""

from __future__ import annotations

import os
import re
import subprocess
import sys


def main() -> int:
    """转换一个 Python 文件，并修正 Doxygen 的保留 author 标签。

    Returns:
        转换器的退出状态码。
    """
    if len(sys.argv) != 2:
        sys.stderr.write("Usage: doxygen_filter.py <python-file>\n")
        return 2

    environment = os.environ.copy()
    environment["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        ["doxypypy", "-a", "-c", sys.argv[1]],
        capture_output=True,
        check=False,
        encoding="utf-8",
        env=environment,
        text=True,
    )
    if result.stderr:
        sys.stderr.write(result.stderr)
    if result.returncode:
        return result.returncode

    converted = re.sub(
        r"(?m)^([ \t]*)# @author:\s*(.*)$",
        r"\1## @property author\n\1# \2",
        result.stdout,
    )
    lines = converted.splitlines(keepends=True)
    class_docs: list[tuple[int, str]] = []
    for index, line in enumerate(lines):
        class_match = re.match(r"^([ \t]*)class\s+([A-Za-z_]\w*)\b", line)
        if class_match is None:
            continue

        indent, class_name = class_match.groups()
        block_start = index
        while block_start > 0:
            previous = lines[block_start - 1]
            if previous.strip() and not previous.lstrip().startswith("#"):
                break
            block_start -= 1
        if not any("@brief" in item for item in lines[block_start:index]):
            continue

        class_docs.append((block_start, f"{indent}## @class {class_name}\n"))
    for block_start, class_doc in reversed(class_docs):
        lines.insert(block_start, class_doc)

    sys.stdout.write("".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
