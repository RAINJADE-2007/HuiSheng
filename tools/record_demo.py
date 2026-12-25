"""Shared recording helpers. Run record_twenty.py for the full walkthrough."""
import base64
import json
import subprocess
import time
from browser_check import HOME
from demo_server import FILES
from cloud_samples import SampleService, MemoraX, default_receipts

POINTER = """
() => {
    const cursor=document.createElement('div');
    cursor.id='pointerFilm';cursor.setAttribute('aria-hidden','true');
    document.body.append(cursor);
    const panel=document.getElementById('panel');
    new MutationObserver(()=> (panel.open?panel:document.body).append(cursor)).observe(panel,{attributes:true,attributeFilter:['open']});
    document.addEventListener('mousemove',e=>cursor.style.transform='translate('+(e.clientX-13)+'px,'+(e.clientY-13)+'px)',true);
    document.addEventListener('pointerdown',()=>{
        cursor.classList.remove('pulse');cursor.getBoundingClientRect();cursor.classList.add('pulse');
    },true);
}
"""


class Film:
    def __init__(self, folder, w, online):
        self.folder = folder
        self.w = w
        self.online = online
        self.page = w.page
        self.frames = []
        self.captions = []
        self.session = self.page.context.new_cdp_session(self.page)
        self.page.add_style_tag(url="/capture.css")
        self.page.evaluate(POINTER)
        self.page.evaluate("document.fonts.ready")
        self.page.wait_for_timeout(150)
        self.session.on("Page.screencastFrame", self.frame)
        self.begin = time.perf_counter()
        self.session.send(
            "Page.startScreencast",
            dict(format="jpeg", quality=94, maxWidth=1920, maxHeight=984, everyNthFrame=1),
        )

    def frame(self, data):
        now = time.perf_counter() - self.begin
        self.session.send("Page.screencastFrameAck", dict(sessionId=data["sessionId"]))
        name = f"f{len(self.frames):05}.jpg"
        (self.folder / name).write_bytes(base64.b64decode(data["data"]))
        self.frames.append((now, name))

    def say(self, chapter, text):
        start = time.perf_counter() - self.begin if self.captions else 0.0
        self.captions.append((start, chapter, text, "MemoraX 实测" if self.online else "本机演示"))
        print(f"{start:5.1f}  {chapter}  {text}", flush=True)

    def pause(self, sec=2.5):
        self.page.wait_for_timeout(round(sec * 1000))

    def move(self, target):
        if isinstance(target, str):
            target = self.w.button(target)
        target.scroll_into_view_if_needed()
        target.hover()
        self.pause(0.46)
        return target

    def press(self, target, request=True):
        target = self.move(target)
        if request:
            self.w.send(target)
        else:
            target.click()
        self.pause(0.25)

    def visit(self, t):
        self.press(self.w.el('#nav [data-t="' + str(t) + '"]'))

    def scroll(self, by):
        self.page.evaluate('(top)=>window.scrollBy({top,behavior:"smooth"})', by)
        self.pause(0.57)

    def fill(self, name, text):
        target = self.move(self.w.field(name))
        target.fill("")
        for ch in text:
            self.page.keyboard.insert_text(ch)
            self.pause(0.1)

    def close(self):
        end = time.perf_counter() - self.begin
        self.session.send("Page.stopScreencast")
        if len(self.frames) < 20:
            raise RuntimeError("录屏帧不足。")
        (self.folder / "timing.json").write_text(
            json.dumps(dict(frames=self.frames, captions=self.captions, duration=end), ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"采集完成 {end:.1f} 秒 · {len(self.frames)} 个画面变化。", flush=True)


HEADER = """[Script Info]
Title: 洄声 · 七个赛道的实际操作
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Chapter,Microsoft YaHei,32,&H00CEEFB0,&H00FFFFFF,&H00102B30,&H00102B30,-1,0,0,0,100,100,0,0,1,0,0,4,0,0,0,1
Style: Sentence,Microsoft YaHei,34,&H00FFFFFF,&H00FFFFFF,&H00102B30,&H00102B30,0,0,0,0,100,100,0,0,1,0,0,4,0,0,0,1
Style: Tag,Microsoft YaHei,25,&H00D4D6AE,&H00FFFFFF,&H00102B30,&H00102B30,0,0,0,0,100,100,0,0,1,0,0,6,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def timecode(sec, ass=True):
    unit = 100 if ass else 1000
    total = round(max(sec, 0) * unit)
    s, frac = divmod(total, unit)
    h, m = divmod(s // 60, 60)
    if ass:
        return f"{h}:{m:02}:{s%60:02}.{frac:02}"
    return f"{h:02}:{m:02}:{s%60:02},{frac:03}"


def render(folder, target):
    from imageio_ffmpeg import get_ffmpeg_exe

    ffmpeg = get_ffmpeg_exe()
    timeline = json.loads((folder / "timing.json").read_text("utf-8"))
    seconds = timeline["duration"]
    assert 0 < seconds < 600
    frames = timeline["frames"]
    frames[0][0] = 0
    merged = {}
    for start, name in frames:
        merged[round(start * 25)] = name
    ticks = sorted(merged)
    script = ["ffconcat version 1.0"]
    for idx, at in enumerate(ticks):
        end = ticks[idx + 1] if idx + 1 < len(ticks) else max(at + 1, round(seconds * 25))
        script.extend([f"file {merged[at]}", f"duration {(end-at)/25:.3f}"])
    script.append(f"file {merged[ticks[-1]]}")
    (folder / "list.ffconcat").write_text("\n".join(script) + "\n", encoding="ascii")
    ass = [HEADER]
    srt = []
    for i, (start, label, text, status) in enumerate(timeline["captions"]):
        end = timeline["captions"][i + 1][0] if i + 1 < len(timeline["captions"]) else seconds
        for x, style, line in [(50, "Chapter", label), (261, "Sentence", text), (1870, "Tag", status)]:
            data = "{\\pos(" + str(x) + ",1033)}" + line
            ass.append(f"Dialogue: 0,{timecode(start)},{timecode(end)},{style},,0,0,0,,{data}")
        srt.append(f"{i+1}\n{timecode(start,False)} --> {timecode(end,False)}\n{label}　{text}\n")
    ass.append(
        "Dialogue: 0,0:00:00.00,"
        + timecode(seconds)
        + r",Chapter,,0,0,0,,{\an7\p1\c&HACD875&\move(-1920,984,0,984)}m 0 0 l 1920 0 1920 5 0 5 0 0"
    )
    target = target.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.suffix.lower() != ".mp4":
        raise ValueError("目标格式为 MP4")
    (folder / "captions.ass").write_text("\n".join(ass) + "\n", encoding="utf-8-sig")
    target.with_suffix(".srt").write_text("\n".join(srt) + "\n", encoding="utf-8-sig")
    tmp = folder / "render.mp4"
    subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "1",
            "-i",
            "list.ffconcat",
            "-vf",
            "fps=25,scale=1920:984:flags=lanczos:in_range=pc:out_range=tv,setsar=1,pad=1920:1080:0:0:color=0x103946,ass=captions.ass,format=yuv420p",
            "-frames:v",
            str(round(seconds * 25)),
            "-color_range",
            "tv",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "16",
            "-threads",
            "4",
            "-movflags",
            "+faststart",
            "-metadata",
            "title=洄声 · 七赛道操作回放",
            str(tmp),
        ],
        cwd=folder,
        check=True,
    )
    subprocess.run(
        [ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", str(tmp), "-f", "null", "-"],
        cwd=folder,
        check=True,
    )
    import shutil

    shutil.copyfile(tmp, target)
    print(f"已检查全片解码，{seconds:.1f} 秒，{target.stat().st_size/1e6:.2f} MB。")


if __name__=="__main__":
    print("请使用 python -B -X utf8 tools/record_twenty.py --help 查看实录选项。")
