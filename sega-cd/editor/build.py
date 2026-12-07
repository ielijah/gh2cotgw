"""Build the standalone Windows Forms editor using the Windows .NET compiler."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def main():
    pairs = read("build/manifest.json")["paired_glyphs"]
    lines = ["P\t" + code + "\t" + pair for pair, code in pairs.items()]
    for path in ("translation/interface.json", "translation/gameplay-dialogue.json"):
        for row in read(path):
            if row.get("file") == "SMAIN.PRG;1" and "ja" in row and "ru" in row:
                if 0x2b000 <= int(row["offset"], 16) < 0x36000 and "\n" not in row["ru"]:
                    lines.append("N\t" + row["offset"] + "\t" + row["ru"])
    for row in read("assets/harem-generated/manifest.json"):
        lines.append("C\t%d\t%d" % (row["culture"], row["card"]))
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory() as temp:
        metadata = Path(temp) / "labels.tsv"
        metadata.write_text("\n".join(lines), encoding="utf-8")
        subprocess.run([compiler, "/nologo", "/target:winexe", "/optimize+", "/codepage:65001",
                        "/reference:System.Windows.Forms.dll", "/reference:System.Drawing.dll",
                        "/resource:" + str(metadata) + ",labels", "/out:" + str(HERE / "GenghisEditor.exe"),
                        *map(str, sorted(HERE.glob("*.cs")))], check=True)


if __name__ == "__main__":
    main()
