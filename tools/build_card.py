"""Print the standalone A4 source with Chromium. Verify the page count and Chinese content."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import subprocess

import pymupdf
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "演示材料"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", type=Path)
    ap.add_argument("--channel", default="msedge")
    args = ap.parse_args()
    with TemporaryDirectory() as folder:
        pdf = Path(folder) / "card.pdf"
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel=args.channel, headless=True)
            page = browser.new_page()
            page.goto((ART / "记忆说明卡.html").as_uri(), wait_until="load")
            page.emulate_media(media="print")
            page.evaluate("document.fonts.ready")
            if not page.evaluate("Array.from(document.images).every(el=>el.complete&&el.naturalWidth>0)"):
                raise RuntimeError("缺少插画")
            print(
                "内容高度",
                page.evaluate("document.querySelector('footer').getBoundingClientRect().bottom"),
                "px",
            )
            page.pdf(
                path=str(pdf), format="A4", prefer_css_page_size=True, print_background=True, tagged=True
            )
            browser.close()
        with pymupdf.open(pdf) as doc:
            print("总页数", len(doc))
            if args.preview:
                args.preview.parent.mkdir(parents=True, exist_ok=True)
                exe = shutil.which("pdftoppm")
                if exe:
                    subprocess.run(
                        [
                            exe,
                            "-scale-to",
                            "1250",
                            "-singlefile",
                            "-png",
                            str(pdf),
                            str(args.preview.with_suffix("")),
                        ],
                        check=True,
                    )
                else:
                    doc[0].get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).save(str(args.preview))
            if len(doc) != 1:
                raise RuntimeError("说明卡必须恰好一页")
            text = "".join(doc[0].get_text().split())
            for label in (
                "洄声",
                "同一句话",
                "记住什么",
                "怎么取回",
                "如何更正",
                "云端副本",
                "MemoraX接口文档",
            ):
                if label not in text:
                    raise RuntimeError("说明卡缺字 " + label)
            if "file:" in text or "Users" in text:
                raise RuntimeError("不可包含本机路径")
            if abs(doc[0].rect.width - 595) > 2 or abs(doc[0].rect.height - 842) > 2:
                raise RuntimeError("尺寸异常")
            print("文本与 A4 尺寸验证通过", len(text), "字")
        shutil.copyfile(pdf, ART / "洄声_记忆说明卡.pdf")


if __name__ == "__main__":
    main()
